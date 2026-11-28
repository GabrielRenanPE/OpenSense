#!/usr/bin/env python3
"""All system trees and executors are injected. No real maintenance commands."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('maintenance',PROJECT/'maintenance/opensense_maintenance.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
KERNEL='7.3.1-1-cachyos'

class FakePlatform(m.Platform):
    """Files created by the test actor represent root-owned virtual installs.

    Real uid remains unchanged. Hashes and mode bits still use real temporary
    files. Production Platform and its mandatory uid-0 check are untouched.
    """
    def installed_metadata(self, path):
        metadata = super().installed_metadata(path)
        if metadata and metadata['uid'] == os.geteuid():
            return {**metadata, 'uid': 0}
        return metadata

class FakeRunner:
    def __init__(self,system):
        self.s=system;self.calls=[];self.installed=False;self.registered=False;self.fail='';self.bad_image=False;self.skip_image=False
        self.listing='init\nusr/lib/modules/'+KERNEL+'/kernel/test.ko\n';self.mount_options='rw,relatime';self.mount_source='/dev/test-esp';self.service='disabled';self.skip_service=False
    def run(self,args,timeout=0,check=True):
        name=Path(args[0]).name;rest=list(args[1:]);self.calls.append([name,*rest]);out='';code=0
        assert name not in ['efibootmgr','limine-install','grub-install','pacman','dracut','modprobe','rmmod']
        if self.fail==name+':'+(rest[0] if rest else ''):code=1
        elif name=='dkms':
            if rest[0]=='status':out=(m.DRIVER+'/'+m.DRIVER_VERSION+', '+KERNEL+', x86_64: installed (Original modules exist)\n') if self.installed else (m.DRIVER+'/'+m.DRIVER_VERSION+': added\n' if self.registered else '')
            elif rest[0]=='add':self.registered=True
            elif rest[0]=='install':self.installed=True
            elif rest[0] in ['remove','uninstall']:
                self.installed=False
                if rest[0]=='remove':self.registered=False
        elif name=='modinfo':
            out='0.1.0\n' if 'version' in rest else ('/usr/lib/modules/'+KERNEL+('/updates/dkms/acer-wmi.ko.zst\n' if self.installed else '/kernel/drivers/platform/x86/acer-wmi.ko.zst\n'))
        elif name=='lsinitcpio':out='not an image\n' if self.bad_image else self.listing
        elif name=='systemctl':
            if rest[0]=='is-enabled':out=self.service+'\n'
            elif not self.skip_service:self.service='enabled' if rest[0]=='enable' else 'disabled'
        elif name=='findmnt':out=json.dumps({'filesystems':[{'target':'/boot','source':self.mount_source,'fstype':'vfat','options':self.mount_options}]})
        elif name=='limine-mkinitcpio' and not self.skip_image:
            image=self.s.path('/boot/'+'a'*32+'/linux-cachyos/initramfs')
            image.write_bytes(image.read_bytes()+b'new')
            set_entry(self.s)
        if code and check:raise m.Refused('simulated '+self.fail)
        return subprocess.CompletedProcess(args,code,out,'simulated failure' if code else '')

def put(s,name,text):
    p=s.path(name);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text);return p

def set_entry(s):
    import hashlib
    image='/boot/'+'a'*32+'/linux-cachyos/initramfs'
    hash=hashlib.blake2b(s.path(image).read_bytes()).hexdigest()
    put(s,'/boot/limine.conf','module_path: boot():'+image[len('/boot'): ]+'#'+hash+'\n')

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='opensense-maintenance-test-')
        self.root=Path(self.temp.name);self.s=FakePlatform(self.root,kernel=KERNEL,arch='x86_64');self.runner=FakeRunner(self.s);self.s.runner=self.runner
        for tool in ['dkms','make','gcc','modinfo','depmod','lsinitcpio','systemctl','limine-mkinitcpio','findmnt','python3']:
            put(self.s,'/usr/bin/'+tool,'fixture, never executed')
        put(self.s,'/etc/os-release','ID=cachyos\n');put(self.s,'/etc/machine-id','a'*32)
        put(self.s,'/sys/class/dmi/id/sys_vendor','Acer');put(self.s,'/sys/class/dmi/id/product_name','Nitro ANV15-51')
        for slot,vendor in [('0000:00:02.0','0x8086'),('0000:01:00.0','0x10de')]:
            put(self.s,'/sys/bus/pci/devices/'+slot+'/vendor',vendor)
            put(self.s,'/sys/bus/pci/devices/'+slot+'/class','0x030000')
        put(self.s,'/usr/lib/modules/'+KERNEL+'/pkgbase','linux-cachyos');put(self.s,'/usr/lib/modules/'+KERNEL+'/vmlinuz','kernel')
        put(self.s,'/lib/modules/'+KERNEL+'/build/Module.symvers','symbols');put(self.s,'/lib/modules/'+KERNEL+'/build/.config','CONFIG_CC_IS_GCC=y')
        put(self.s,'/etc/pacman.d/hooks/90-mkinitcpio-install.hook','Exec = /usr/share/libalpm/scripts/limine-mkinitcpio-install')
        put(self.s,'/boot/'+'a'*32+'/linux-cachyos/initramfs','initial-image')
        put(self.s,'/boot/'+'a'*32+'/linux-cachyos/vmlinuz','kernel');set_entry(self.s)
        self.source=PROJECT/'drivers/acer-wmi-opensense-0.1.0'
    def tearDown(self):self.temp.cleanup()
    def plan(self,action='install'):return m.driver_plan(self.s,action,self.source)
    def stage(self,version='new'):
        stage=self.root/'stage'
        for path,mode in m.APP_FILES.items():
            f=stage/path.lstrip('/');f.parent.mkdir(parents=True,exist_ok=True);f.write_text(version+path);os.chmod(f,mode)
        return stage
    def test_install_clean_no_boot_if_module_not_embedded(self):
        plan=self.plan();self.assertEqual(plan['errors'],[]);self.assertFalse(plan['needs_sync'])
        m.driver_apply(self.s,'install',self.source,plan['id']);self.assertTrue(self.runner.installed)
        self.assertFalse(any(x[0] in ['limine-mkinitcpio','mkinitcpio'] for x in self.runner.calls))
    def test_reinstall_is_noop(self):
        self.runner.installed=True
        plan=self.plan();self.assertTrue(plan['noop']);self.runner.calls=[]
        result=m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertEqual(result['state'],'unchanged');self.assertFalse(any(x[0]=='dkms' and x[1]!='status' for x in self.runner.calls))
    def test_incompatible_hardware_and_kernel(self):
        put(self.s,'/sys/class/dmi/id/product_name','Other');self.s.kernel='6.18.55-2-cachyos-lts'
        plan=self.plan();self.assertTrue(plan['errors'])
        with self.assertRaises(m.Refused):m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertFalse(any(x[:2]==['dkms','install'] for x in self.runner.calls))
    def test_missing_dependency_before_mutation(self):
        self.s.path('/usr/bin/dkms').unlink();plan=self.plan();self.assertTrue(plan['errors'])
        with self.assertRaises(m.Refused):m.driver_apply(self.s,'install',self.source,plan['id'])
    def test_boot_mount_change_invalidates_plan(self):
        plan=self.plan();self.runner.mount_source='/dev/other-esp'
        with self.assertRaisesRegex(m.Refused,'estado mudou'):m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertFalse(self.runner.installed)
    def test_readonly_boot_refused(self):
        self.runner.mount_options='ro,relatime';plan=self.plan()
        self.assertTrue(any('somente leitura' in e for e in plan['errors']))
        with self.assertRaises(m.Refused):m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertFalse(self.runner.installed)
    def test_boot_configuration_change_invalidates_plan(self):
        plan=self.plan();put(self.s,'/etc/mkinitcpio.conf','HOOKS=(new-hook)')
        with self.assertRaisesRegex(m.Refused,'estado mudou'):m.driver_apply(self.s,'install',self.source,plan['id'])
    def test_depmod_failure_reverts_new_installation(self):
        self.runner.fail='depmod:-a';plan=self.plan()
        with self.assertRaises(m.Refused):m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertFalse(self.runner.installed)
        self.assertTrue(any(x[:2]==['dkms','uninstall'] for x in self.runner.calls))
    def test_build_failure_preserves_previous_registration(self):
        self.runner.registered=True;self.runner.fail='dkms:build';plan=self.plan()
        with self.assertRaises(m.Refused):m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertFalse(any(x[:2]==['dkms','remove'] for x in self.runner.calls))
    def test_build_failure_reverts_only_new_registration(self):
        self.runner.fail='dkms:build';plan=self.plan()
        with self.assertRaises(m.Refused):m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertTrue(any(x[:2]==['dkms','remove'] for x in self.runner.calls))
    def test_stale_plan_rejected(self):
        plan=self.plan();put(self.s,m.OWN_CONFIGS[0],'new setting')
        with self.assertRaisesRegex(m.Refused,'estado mudou'):m.driver_apply(self.s,'install',self.source,plan['id'])
    def test_embedded_module_requires_explicit_sync(self):
        self.runner.listing+='usr/lib/modules/'+KERNEL+'/acer-wmi.ko.zst\n';plan=self.plan()
        self.assertTrue(plan['needs_sync'])
        with self.assertRaisesRegex(m.Refused,'--sync-boot'):m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertFalse(self.runner.installed)
    def test_generation_and_content_verified(self):
        self.runner.listing+='usr/lib/modules/'+KERNEL+'/acer-wmi.ko.zst\n';plan=self.plan()
        result=m.driver_apply(self.s,'install',self.source,plan['id'],sync=True)
        self.assertEqual(result['state'],'complete');self.assertTrue(any(x[0]=='limine-mkinitcpio' for x in self.runner.calls))
    def test_zero_status_without_published_image_rejected(self):
        item=self.s.boot_artifact(KERNEL);self.runner.skip_image=True
        with self.assertRaisesRegex(m.Refused,'publicação'):self.s.regenerate([item])
    def test_image_without_init_rejected(self):
        self.runner.bad_image=True
        with self.assertRaisesRegex(m.Refused,'/init'):self.s.verify_boot([self.s.boot_artifact(KERNEL)])
    def test_wrong_limine_hash_rejected(self):
        put(self.s,'/boot/limine.conf','module_path: boot():/'+'a'*32+'/linux-cachyos/initramfs#bad\n')
        with self.assertRaisesRegex(m.Refused,'Hash'):self.s.verify_boot([self.s.boot_artifact(KERNEL)])
    def test_pacman_lock_not_removed(self):
        put(self.s,'/var/lib/pacman/db.lck','existing lock');plan=self.plan()
        with self.assertRaises(m.Refused):m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertEqual(self.s.read('/var/lib/pacman/db.lck'),'existing lock')
    def test_unidentified_generator_blocks_maintenance(self):
        self.s.path('/etc/pacman.d/hooks/90-mkinitcpio-install.hook').unlink()
        plan=self.plan();self.assertTrue(any('integração' in e for e in plan['errors']))
    def test_custom_dkms_callback_requires_review(self):
        put(self.s,'/etc/dkms/framework.conf','post_transaction="dracut --force"')
        self.assertTrue(any('Callback' in e for e in self.plan()['errors']))
    def test_limine_external_hook_blocks_sync_without_disabling_it(self):
        hook=put(self.s,'/etc/boot/hooks/post.d/90-custom-enroll','fixture, never executed');os.chmod(hook,0o755)
        self.runner.listing+='usr/lib/modules/'+KERNEL+'/acer-wmi.ko.zst\n';plan=self.plan()
        self.assertTrue(any('Hooks externos' in e for e in plan['errors']))
        with self.assertRaises(m.Refused):m.driver_apply(self.s,'install',self.source,plan['id'],sync=True)
        self.assertTrue(hook.exists());self.assertFalse(self.runner.installed)
    def test_mkinitcpio_post_hook_blocks_gpu_without_writing(self):
        with self.fake_envy():
            hook=put(self.s,'/usr/lib/initcpio/post/custom-sign','fixture, never executed');os.chmod(hook,0o755)
            plan=m.gpu_plan(self.s,'hybrid');self.assertTrue(any('Hooks externos' in e for e in plan['errors']))
            with self.assertRaises(m.Refused):m.gpu_apply(self.s,'hybrid',plan['id'])
            self.assertFalse(any(x[0]=='limine-mkinitcpio' for x in self.runner.calls));self.assertTrue(hook.exists())
    def test_boot_module_parameters_require_review(self):
        put(self.s,'/proc/cmdline','quiet acer_wmi.predator_v4=1')
        self.assertTrue(any('linha de boot' in e for e in self.plan()['errors']))
    def test_symlink_source_rejected(self):
        source=self.root/'source';shutil.copytree(self.source,source);(source/'unexpected').symlink_to('/etc/passwd')
        with self.assertRaises(m.Refused):m.driver_plan(self.s,'install',source)
    def test_clean_app_install_and_reinstall(self):
        stage=self.stage();plan=m.app_plan(self.s,stage);m.app_install(self.s,stage,plan['id'])
        plan=m.app_plan(self.s,stage);self.assertTrue(plan['noop']);self.assertEqual(m.app_install(self.s,stage,plan['id'])['state'],'unchanged')
        self.assertFalse(self.runner.calls)
    def test_virtual_root_owner_for_unprivileged_test_actor(self):
        stage=self.stage();m.app_install(self.s,stage,m.app_plan(self.s,stage)['id'])
        native_metadata=m.Platform.installed_metadata
        def ordinary_owner(system,path):
            data=native_metadata(system,path)
            return {**data,'uid':1000} if data else None
        with patch.object(m.Platform,'installed_metadata',ordinary_owner), patch.object(os,'geteuid',return_value=1000):
            self.assertTrue(m.app_plan(self.s,stage)['noop'])
            self.assertEqual(m.app_install(self.s,stage,m.app_plan(self.s,stage)['id'])['state'],'unchanged')
    def test_native_plan_rejects_nonroot_installed_owner(self):
        stage=self.stage();m.app_install(self.s,stage,m.app_plan(self.s,stage)['id'])
        native=m.Platform(self.root,runner=self.runner,kernel=KERNEL,arch='x86_64')
        metadata=m.Platform.installed_metadata
        def ordinary_owner(system,path):
            data=metadata(system,path)
            return {**data,'uid':1000} if data else None
        with patch.object(m.Platform,'installed_metadata',ordinary_owner):
            plan=m.app_plan(native,stage)
        self.assertFalse(plan['noop']);self.assertEqual(set(plan['changes']),set(m.APP_FILES))
        self.assertTrue(all(not info['permissions_ok'] for info in plan['files'].values()))
    def test_wrong_installed_mode_still_requires_repair(self):
        stage=self.stage();m.app_install(self.s,stage,m.app_plan(self.s,stage)['id'])
        path='/usr/local/bin/opensense';os.chmod(self.s.path(path),0o777)
        plan=m.app_plan(self.s,stage)
        self.assertFalse(plan['noop']);self.assertEqual(plan['changes'],[path])
        m.app_install(self.s,stage,plan['id']);self.assertTrue(m.app_plan(self.s,stage)['noop'])
    def test_app_upgrade_and_midway_failure_rollback(self):
        stage=self.stage('old');m.app_install(self.s,stage,m.app_plan(self.s,stage)['id'])
        before={p:self.s.fingerprint(p) for p in m.APP_FILES}
        stage=self.stage('new');plan=m.app_plan(self.s,stage)
        original=m.Transaction.write;calls=0
        def fail(tx,path,data,mode=0o644):
            nonlocal calls
            calls+=1
            if calls==3:raise OSError('simulated disk error')
            return original(tx,path,data,mode)
        with patch.object(m.Transaction,'write',fail):
            with self.assertRaises(m.Refused):m.app_install(self.s,stage,plan['id'])
        self.assertEqual(before,{p:self.s.fingerprint(p) for p in m.APP_FILES})
        m.app_install(self.s,stage,m.app_plan(self.s,stage)['id'])
        self.assertTrue(m.app_plan(self.s,stage)['noop'])
    def test_stage_missing_file_and_symlink(self):
        stage=self.stage();(stage/'usr/local/bin/opensense').unlink()
        with self.assertRaises(m.Refused):m.app_plan(self.s,stage)
        (stage/'usr/local/bin/opensense').symlink_to('/etc/passwd')
        with self.assertRaises(m.Refused):m.app_plan(self.s,stage)
    def test_uninstall_preserves_modified_file(self):
        stage=self.stage();m.app_install(self.s,stage,m.app_plan(self.s,stage)['id'])
        put(self.s,'/usr/local/bin/opensense','other installation')
        plan=m.app_remove_plan(self.s);result=m.app_remove(self.s,plan['id'])
        self.assertIn('/usr/local/bin/opensense',result['preserved']);self.assertEqual(self.s.read('/usr/local/bin/opensense'),'other installation')
    def test_uninstall_refuses_manual(self):
        stage=self.stage();m.app_install(self.s,stage,m.app_plan(self.s,stage)['id'])
        put(self.s,'/sys/class/hwmon/hwmon9/name','acer');put(self.s,'/sys/class/hwmon/hwmon9/pwm1_enable','1')
        plan=m.app_remove_plan(self.s)
        with self.assertRaisesRegex(m.Refused,'Automático'):m.app_remove(self.s,plan['id'])
    def test_unknown_envy_source_no_mutation(self):
        put(self.s,'/usr/lib/python3.14/site-packages/envycontrol.py','unknown code')
        plan=m.gpu_plan(self.s,'integrated');self.assertTrue(plan['errors'])
        with self.assertRaises(m.Refused):m.gpu_apply(self.s,'integrated',plan['id'])
        self.assertFalse(any(x[0]=='limine-mkinitcpio' for x in self.runner.calls))
    def test_missing_graphics_adapter_refused_before_writes(self):
        with self.fake_envy():
            shutil.rmtree(self.s.path('/sys/bus/pci/devices/0000:00:02.0'))
            plan=m.gpu_plan(self.s,'integrated')
            self.assertTrue(any('adaptadores' in e for e in plan['errors']))
            with self.assertRaises(m.Refused):m.gpu_apply(self.s,'integrated',plan['id'])
            self.assertFalse(any(x[0]=='limine-mkinitcpio' for x in self.runner.calls))
    def test_installer_dry_run_really_performs_no_build(self):
        before={str(p.relative_to(PROJECT)):p.stat().st_mtime_ns for p in PROJECT.rglob('*') if p.is_file()}
        r=subprocess.run(['bash',str(PROJECT/'install.sh'),'--dry-run'],cwd=self.root,capture_output=True,text=True,timeout=30)
        self.assertIn('PLANO:',r.stdout)
        self.assertIn(r.returncode,[0,1]) # dependencies can be absent in this host
        after={str(p.relative_to(PROJECT)):p.stat().st_mtime_ns for p in PROJECT.rglob('*') if p.is_file()}
        self.assertEqual(before,after)
    def test_old_application_manifest_migration(self):
        stage=self.stage('old')
        for path,mode in m.APP_FILES.items():
            data=(stage/path.lstrip('/')).read_bytes()
            f=self.s.path(path);f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data);os.chmod(f,mode)
        plan=m.app_plan(self.s,stage);self.assertFalse(plan['noop'])
        m.app_install(self.s,stage,plan['id']);self.assertTrue(self.s.path('/var/lib/opensense/install-manifest.json').is_file())
    def test_false_generation_failure_leaves_partial_journal(self):
        self.runner.listing+='usr/lib/modules/'+KERNEL+'/acer-wmi.ko.zst\n';self.runner.skip_image=True;plan=self.plan()
        with self.assertRaisesRegex(m.Refused,'não reinicie'):m.driver_apply(self.s,'install',self.source,plan['id'],sync=True)
        journals=list(self.s.path('/var/lib/opensense/transactions').glob('*/journal.json'))
        self.assertEqual(json.loads(journals[0].read_text())['state'],'partial-recovery-required')
    def test_conflicting_module_and_lockdown(self):
        put(self.s,'/sys/module/linuwu_sense/present','1');put(self.s,'/sys/kernel/security/lockdown','none [integrity] confidentiality')
        plan=self.plan();self.assertTrue(any('Linuwu' in e for e in plan['errors']));self.assertTrue(any('Lockdown' in e for e in plan['errors']))
    def test_remove_absent_driver_is_noop(self):
        plan=self.plan('remove');self.assertTrue(plan['noop'])
        self.assertEqual(m.driver_apply(self.s,'remove',self.source,plan['id'])['state'],'unchanged')
        self.assertFalse(any(x[:2]==['dkms','remove'] for x in self.runner.calls))
    def test_partial_driver_removal_reports_recovery_required(self):
        self.runner.installed=True;self.runner.fail='dkms:remove';plan=self.plan('remove')
        with self.assertRaisesRegex(m.Refused,'Estado parcial'):m.driver_apply(self.s,'remove',self.source,plan['id'])
        journals=list(self.s.path('/var/lib/opensense/transactions').glob('*/journal.json'))
        self.assertEqual(json.loads(journals[0].read_text())['state'],'partial-recovery-required')
    def test_remove_managed_config_requests_all_affected_images(self):
        self.runner.installed=True;put(self.s,m.OWN_CONFIGS[0],m.MARKER+'\noptions acer_wmi predator_v4=0')
        plan=self.plan('remove');self.assertTrue(plan['needs_sync']);self.assertEqual(plan['managed'],[m.OWN_CONFIGS[0]])
        result=m.driver_apply(self.s,'remove',self.source,plan['id'],sync=True)
        self.assertEqual(result['state'],'complete');self.assertFalse(self.s.path(m.OWN_CONFIGS[0]).exists())
    def test_preexisting_global_settings_unchanged_on_install(self):
        put(self.s,m.OWN_CONFIGS[0],m.MARKER+'\noptions acer_wmi predator_v4=0 force_series=0 force_caps=-1')
        before=self.s.fingerprint(m.OWN_CONFIGS[0]);plan=self.plan()
        m.driver_apply(self.s,'install',self.source,plan['id'])
        self.assertEqual(before,self.s.fingerprint(m.OWN_CONFIGS[0]))
    def test_generic_mkinitcpio_and_competing_dracut(self):
        self.s.path('/usr/bin/limine-mkinitcpio').unlink();self.s.path('/etc/pacman.d/hooks/90-mkinitcpio-install.hook').unlink()
        put(self.s,'/usr/bin/mkinitcpio','fixture');put(self.s,'/etc/mkinitcpio.d/linux-cachyos.preset',"default_image='/boot/initramfs-linux-cachyos.img'")
        self.assertEqual(self.s.integration()['provider'],'mkinitcpio')
        put(self.s,'/usr/share/libalpm/hooks/90-dracut-install.hook','Exec = dracut')
        self.assertEqual(self.s.integration()['provider'],'unknown')
    def fake_envy(self):
        constants={'BLACKLIST_PATH':'/etc/modprobe.d/blacklist-nvidia.conf','UDEV_INTEGRATED_PATH':'/etc/udev/rules.d/50-remove-nvidia.rules',
          'UDEV_PM_PATH':'/etc/udev/rules.d/80-nvidia-pm.rules','XORG_PATH':'/etc/X11/xorg.conf','EXTRA_XORG_PATH':'/etc/X11/xorg.conf.d/10-nvidia.conf',
          'MODESET_PATH':'/etc/modprobe.d/nvidia.conf','SDDM_XSETUP_PATH':'/usr/share/sddm/scripts/Xsetup',
          'LIGHTDM_SCRIPT_PATH':'/etc/lightdm/nvidia.sh','LIGHTDM_CONFIG_PATH':'/etc/lightdm/lightdm.conf.d/20-nvidia.conf'}
        code='import subprocess\n'+'\n'.join(k+' = '+repr(v) for k,v in constants.items())+"""
state='hybrid'
def get_current_mode(): return state
def graphics_mode_switcher(mode,*args):
    global state
    subprocess.run(['systemctl','enable' if mode=='hybrid' else 'disable','nvidia-persistenced.service'])
    cleanup()
    create_file(BLACKLIST_PATH if mode=='integrated' else MODESET_PATH,'test-config')
    state=mode
    rebuild_initramfs()
"""
        file=put(self.s,'/usr/lib/python3.14/site-packages/envycontrol.py',code)
        return patch.object(m,'ENVY_SHA',m.digest(file.read_bytes()))
    def test_gpu_validated_switch_and_journal(self):
        with self.fake_envy():
            plan=m.gpu_plan(self.s,'integrated');self.assertEqual(plan['errors'],[])
            result=m.gpu_apply(self.s,'integrated',plan['id']);self.assertEqual(result['state'],'complete')
            self.assertEqual(self.s.read('/etc/modprobe.d/blacklist-nvidia.conf'),'test-config')
    def test_gpu_stale_plan_refuses_before_writes(self):
        with self.fake_envy():
            plan=m.gpu_plan(self.s,'integrated');put(self.s,'/etc/modprobe.d/nvidia.conf','concurrent manager')
            with self.assertRaisesRegex(m.Refused,'estado mudou'):m.gpu_apply(self.s,'integrated',plan['id'])
            self.assertEqual(self.s.read('/etc/modprobe.d/nvidia.conf'),'concurrent manager')
    def test_gpu_generation_failure_restores_configs_but_reports_unconfirmed_boot(self):
        with self.fake_envy():
            put(self.s,'/etc/modprobe.d/nvidia.conf','old config');plan=m.gpu_plan(self.s,'integrated');self.runner.skip_image=True
            with self.assertRaisesRegex(m.Refused,'Recuperação parcial'):m.gpu_apply(self.s,'integrated',plan['id'])
            self.assertEqual(self.s.read('/etc/modprobe.d/nvidia.conf'),'old config')
            self.assertFalse(self.s.path('/etc/modprobe.d/blacklist-nvidia.conf').exists())
    def test_gpu_both_modes_preserved(self):
        with self.fake_envy():
            for mode in ['integrated','hybrid']:
                with self.subTest(mode=mode):
                    plan=m.gpu_plan(self.s,mode);result=m.gpu_apply(self.s,mode,plan['id'])
                    self.assertEqual(result['state'],'complete')
    def test_gpu_service_false_success_refused(self):
        with self.fake_envy():
            plan=m.gpu_plan(self.s,'hybrid');self.runner.skip_service=True
            with self.assertRaisesRegex(m.Refused,'serviço NVIDIA não confirmado'):m.gpu_apply(self.s,'hybrid',plan['id'])
            self.assertFalse(any(x[0]=='limine-mkinitcpio' for x in self.runner.calls))

if __name__=='__main__':unittest.main(verbosity=2)
