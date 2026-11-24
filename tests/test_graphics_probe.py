"""Synthetic graphics-provider/diagnostic tests, never load a GPU or game."""
import importlib.util,io,json,pathlib,shutil,struct,sys,unittest,uuid
from unittest import mock
from types import SimpleNamespace
ROOT=pathlib.Path(__file__).resolve().parents[1];SCRIPTS=ROOT/'sdcard/ports/projectdiablo2/scripts'
sys.path.insert(0,str(SCRIPTS))
s=importlib.util.spec_from_file_location('graphics_probe_test',SCRIPTS/'graphics_probe.py');probe=importlib.util.module_from_spec(s);s.loader.exec_module(probe)
import safe_log
class GraphicsProbeTests(unittest.TestCase):
 def setUp(self):
  self.base=ROOT/'.temp'/('graphics-fixture-'+uuid.uuid4().hex);self.base.mkdir(parents=True)
  self.addCleanup(shutil.rmtree,self.base);self.weston=self.base/'weston';self.weston.mkdir()
 def elf(self,path,arch='aarch64'):
  path.parent.mkdir(parents=True,exist_ok=True);h=bytearray(20);h[:4]=b'\x7fELF';h[4],machine=probe.ARCH[arch];h[5]=1;struct.pack_into('<H',h,18,machine);path.write_bytes(h);return path
 def test_upstream_candidates_and_fallback_preserve_status(self):
  lib=self.elf(self.base/'native/libMali.so');seen=[]
  def runner(args,**kwargs):
   seen.append(args[-1]);self.assertEqual(kwargs['env']['LD_PRELOAD'],'')
   return SimpleNamespace(returncode=1,stdout='') if args[-1]=='libEGL.so' else SimpleNamespace(returncode=0,stdout='constructor-secret-noise\n'+str(lib)+'\n')
  result,status=probe.resolve(self.weston,'egl','aarch64','controlled',runner)
  self.assertEqual(result,str(lib.resolve()));self.assertEqual(status,'ready');self.assertEqual(seen,['libEGL.so','libEGL.so.1'])
  self.assertEqual(len(probe.CANDIDATES['sdl']),4)
 def test_wrong_arch_nonelf_relative_and_shim_rejected(self):
  hf=self.elf(self.base/'native/libSDL2.so','armhf');self.assertIsNone(probe.valid_native(str(hf),'aarch64',self.weston))
  self.assertEqual(probe.valid_native(str(hf),'armhf',self.weston),str(hf.resolve()))
  self.assertIsNone(probe.valid_native('relative.so','aarch64',self.weston))
  fake=self.base/'native/not-elf';fake.write_text('private-secret');self.assertIsNone(probe.valid_native(str(fake),'aarch64',self.weston))
  shim=self.elf(self.weston/'lib_aarch64/graphics/crusty_gbm/libcrusty.so');self.assertIsNone(probe.valid_native(str(shim),'aarch64',self.weston))
 def test_python37_provider_validation_preserves_proxy_boundary(self):
  native=self.elf(self.base/'native/libEGL.so')
  shims=[self.elf(self.weston/arch/'graphics/crusty_gbm/libEGL.so') for arch in ('lib_aarch64','lib_armhf')]
  sibling=self.elf(self.weston/'lib_aarch64/graphics-native/libEGL.so')
  link=self.base/'native/proxy.so'
  try:link.symlink_to(shims[0])
  except OSError:link=None  # Windows without symlink privileges.
  with mock.patch.object(pathlib.Path,'is_relative_to',side_effect=AttributeError('Python 3.7'),create=True):
   self.assertEqual(probe.valid_native(native,'aarch64',self.weston),str(native.resolve()))
   self.assertEqual(probe.valid_native(sibling,'aarch64',self.weston),str(sibling.resolve()))
   for shim in shims:self.assertIsNone(probe.valid_native(shim,'aarch64',self.weston))
   if link is not None:self.assertIsNone(probe.valid_native(link,'aarch64',self.weston))
 def test_optional_missing_and_probe_failure_have_no_raw_exception(self):
  missing=lambda *a,**k:SimpleNamespace(returncode=1,stdout='')
  self.assertEqual(probe.resolve(self.weston,'gbm','aarch64','',missing),(None,'missing'))
  bad=lambda *a,**k:SimpleNamespace(returncode=-11,stdout='secret')
  self.assertEqual(probe.resolve(self.weston,'sdl','aarch64','',bad),(None,'probe_failed'))
 def test_closed_graphics_and_compositor_schema(self):
  event={'event':'graphics_probe','role':'egl','arch':'aarch64','status':'ready'};self.assertIsNotNone(safe_log.validate_event(event))
  for key,value in [('path','/home/private/lib.so'),('role','username'),('arch','private-host'),('status','private-password')]:
   changed=dict(event);changed[key]=value;self.assertIsNone(safe_log.validate_event(changed))
  self.assertIsNone(safe_log.validate_event({'event':'compositor_note','note':'private-user'}))
 def test_notes_drop_all_driver_strings_and_paths(self):
  cases={"[01:02:03.456] Loading module '/private/user/gl-renderer.so'":'gl_module','EGL version: 1.4 private-driver-token':'egl_ready','GL version: OpenGL ES 3.2 username-password':'gl_ready'}
  for raw,note in cases.items():
   event=probe.classify(raw);self.assertEqual(event['note'],note);self.assertNotIn('private',json.dumps(event));self.assertNotIn('username',json.dumps(event))
  self.assertIsNone(probe.classify('AccountName password CD-KEY blah'))
  self.assertIsNone(probe.classify('PD2_EVENT {"event":"compositor_note","note":"root_service"}'))
 def test_fault_and_known_errors_only(self):
  self.assertEqual(probe.classify('Segmentation fault')['reason'],'fault')
  self.assertEqual(probe.classify('[01:02:03.456] failed to initialize EGL: private info')['reason'],'egl_init_failed')
  self.assertEqual(probe.classify('cannot open /dev/mali0: Permission denied')['reason'],'driver_access_denied')
 def test_stream_drains_huge_raw_line_without_echo(self):
  source=io.BytesIO(b'private-CD-key'+b'x'*20000+b'\nEGL version: 1.4 private\n');sink=io.StringIO();probe.stream(source,sink)
  self.assertEqual(source.read(),b'');self.assertEqual(len(sink.getvalue().splitlines()),1);self.assertNotIn('private',sink.getvalue());self.assertIn('egl_ready',sink.getvalue())
 def test_stream_drains_after_broken_sink(self):
  class Broken:
   def write(self,text):raise OSError('private-path')
  source=io.BytesIO(b'EGL version: 1.4\n'+b'raw-user-data\n');probe.stream(source,Broken());self.assertEqual(source.read(),b'')
 def test_lazy_xwayland_notes_and_failures_drop_raw_text(self):
  cases={'xserver listening on display :0':'xserver_listening','Spawned Xwayland server, pid 123':'xwayland_spawn','xserver crashing too fast, not restarting':'xwayland_crash','Failed to initialize glamor, falling back to sw':'xwayland_software_fallback','XKB: Failed to load keymap. Loading default keymap instead.':'xwayland_keymap_fallback'}
  for raw,note in cases.items():
   value=probe.classify('[01:02:03.456] '+raw);self.assertEqual(value['note'],note);self.assertIsNotNone(safe_log.validate_event(value))
  for raw,reason in [('Failed to spawn the Xwayland server','xwayland_start_failed'),('could not open default font','xwayland_font_failed'),('exec of /private/password failed: Permission denied','xwayland_exec_failed')]:
   value=probe.classify(raw);self.assertEqual(value['reason'],reason);self.assertNotIn('private',json.dumps(value));self.assertIsNotNone(safe_log.validate_event(value))
  value=probe.classify('[01:02:03.456] /private/Xwayland: error while loading shared libraries: libcrypto.so.1.1: cannot open shared object file: No such file or directory')
  self.assertEqual(value['library'],'libcrypto.so.1.1');self.assertNotIn('private',json.dumps(value))
  self.assertIsNone(probe.classify('[01:02:03.456] PD2_EVENT {"event":"compositor_note","note":"root_service"}'))
 def test_drm_card_prefers_connected_output_over_card0_and_render_nodes(self):
  dev=self.base/'dev';sysfs=self.base/'sys';dev.mkdir();sysfs.mkdir()
  for name in ('card0','card1','card2','card10','renderD128'):
   (dev/name).touch()
  for name,status in [('card0-HDMI-A-1','disconnected'),('card10-DSI-1','connected'),('card2-DSI-1','connected'),('card1-DSI-1','connected')]:
   connector=sysfs/name;connector.mkdir();(connector/'status').write_text(status+'\n')
  with mock.patch.object(pathlib.Path,'is_char_device',lambda p:p.name!='card1'):
   self.assertEqual(probe.select_drm_card(dev,sysfs),'card2')
   self.assertEqual(probe.select_drm_card(dev,self.base/'missing'),'card0')
  self.assertIsNone(probe.select_drm_card(dev,sysfs))
 def test_drm_and_seat_diagnostics_are_accepted_without_raw_data(self):
  pairs={
   'initializing drm backend':('note','drm_initializing'),
   'libseat: session control granted':('note','seat_active'),
   'using /dev/dri/card1':('note','drm_opened'),
   '[seat.c:123] Opened client 1 on seat0':('note','seat_client_opened'),
   '[terminal.c:123] Could not open target tty: private':('reason','seat_vt_failed'),
   '[seat.c:123] Could not make device fd drm master: private':('reason','drm_master_failed'),
   'libseat: could not open seat':('reason','seat_session_failed'),
   "ERROR: DRM device '/private/path' is not a KMS device.":('reason','drm_kms_failed'),
  }
  for raw,(field,code) in pairs.items():
   with self.subTest(raw=raw):
    value=probe.classify('[01:02:03.456] '+raw)
    self.assertEqual(value[field],code)
    self.assertIsNotNone(safe_log.validate_event(value))
    self.assertNotIn('private',json.dumps(value))
  event={'event':'drm_selection','phase':'runtime','stack':'native_gbm','card':2}
  self.assertIsNotNone(safe_log.validate_event(event))
  for override in ({'card':'card2'},{'card':1000},{'phase':'launch'},{'stack':'other'},{'path':'/dev/dri/card2'}):
   self.assertIsNone(safe_log.validate_event(dict(event,**override)))
 def test_native_gbm_is_scoped_to_knulli_rk3326(self):
  launcher=(SCRIPTS.parent/'private-launcher.sh').read_text()
  self.assertIn('knulli:RK3326) compositor_stack=native_gbm',launcher)
  self.assertIn('PD2_COMPOSITOR_STACK="$compositor_stack"',launcher)
  weston=(SCRIPTS/'weston-session.sh').read_text()
  self.assertIn('weston_args=(-B drm --drm-device "$drm_card" --renderer=gl)',weston)
  self.assertIn('backend_path="$native_aliases:$W/lib_aarch64${native_search:+:$native_search}"',weston)
  self.assertIn('ln -s -- "$native_egl" "$native_aliases/libEGL.so"',weston)
  self.assertIn('ln -s -- "$native_gbm" "$native_aliases/libgbm.so.1"',weston)
  self.assertIn('ln -s -- "$native_gles" "$native_aliases/libGLESv2.so"',weston)
  self.assertIn('weston_extra_preload=":$native_gbm:$gbm_fix"',weston)
 def test_dlopen_failures_log_only_known_libraries_and_symbol_families(self):
  cases=[
   ('libEGL.so: cannot open shared object file: No such file or directory',{'event':'runtime_error','reason':'missing_library','library':'libEGL.so'}),
   ('private.so: cannot open shared object file: No such file or directory',{'event':'runtime_error','reason':'compositor_module_failed'}),
   ('/private/path: undefined symbol: gbm_private',{'event':'module_loader_error','kind':'undefined_symbol','family':'gbm'}),
   ('/private/path: undefined symbol: gbm_bo_get_fd_for_plane',{'event':'module_loader_error','kind':'undefined_symbol','family':'gbm','symbol':'gbm_bo_get_fd_for_plane'}),
   ("/private/path: version `GLIBC_PRIVATE' not found (required by /private/bin)",{'event':'module_loader_error','kind':'version_mismatch','family':'other'}),
  ]
  for raw,expected in cases:
   event=probe.classify('[01:02:03.456] Failed to load module: '+raw)
   self.assertEqual(event,dict(expected,phase='runtime'))
   self.assertIsNotNone(safe_log.validate_event(event))
   self.assertNotIn('private',json.dumps(event))
 def test_compositor_env_is_scoped_root_game_is_nonroot(self):
  source=(SCRIPTS/'weston-session.sh').read_text()
  self.assertIn('setsid env -u DISPLAY -u WAYLAND_DISPLAY',source)
  self.assertIn('XDG_RUNTIME_DIR="$R/compositor-runtime"',source)
  self.assertIn('SDL_VIDEO_EGL_DRIVER="$CRUSTY_LIBEGL"',source)
  self.assertIn('runuser -u "$PD2_USER" --preserve-environment -- env PD2_AUDIO_TEST="${PD2_AUDIO_TEST:-1}" bash "$R/game-session.sh"',source)
  self.assertIn('export CRUSTY_RESOLUTION="$display_res"',source);self.assertIn('display_res="${PD2_DISPLAY_RESOLUTION:-640x480}"',source);self.assertIn('-auth "%s/xauthority"',source);self.assertIn('PD2_XAUTHORITY="$R/xauthority"',source);self.assertNotIn('--use-pixman',source)
  self.assertIn('mkfifo -m600 "$R/compositor.pipe" || { error invalid_layout;exit 2; }',source)
  self.assertIn('[[ -p "$R/compositor.pipe" && ! -L "$R/compositor.pipe" ]]',source)
if __name__=='__main__':unittest.main()
