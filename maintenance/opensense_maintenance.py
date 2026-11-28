#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Explicit, planned maintenance. No automatic EFI repair or package installation.

Platform/Runner are injected in tests; the CLI never accepts a fake system root
or arbitrary command. Qt remains the application; this is a stdlib-only tool.
"""
import argparse
import contextlib
import fcntl
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
import uuid

APP_VERSION = '0.6.6-beta'
DRIVER = 'acer-wmi-opensense'
DRIVER_VERSION = '0.1.0'
ENVY_SHA = '7b77b61e48e0a564e199ebd68315ab419ede4b4e9b7c43e7adee7081c55b98c1'
MARKER = '# Managed by OpenSense acer-wmi-opensense 0.1.0'
OWN_CONFIGS = ['/etc/modprobe.d/zzzz-opensense-anv15-51.conf', '/etc/modules-load.d/opensense-anv15-51.conf']
ENVY_FILES = ['/etc/modprobe.d/blacklist-nvidia.conf', '/etc/udev/rules.d/50-remove-nvidia.rules',
 '/etc/udev/rules.d/80-nvidia-pm.rules', '/etc/X11/xorg.conf', '/etc/X11/xorg.conf.d/10-nvidia.conf',
 '/etc/modprobe.d/nvidia.conf', '/etc/lightdm/nvidia.sh', '/etc/lightdm/lightdm.conf.d/20-nvidia.conf',
 '/etc/X11/xorg.conf.d/90-nvidia.conf', '/lib/udev/rules.d/50-remove-nvidia.rules', '/lib/udev/rules.d/80-nvidia-pm.rules',
 '/usr/share/sddm/scripts/Xsetup', '/usr/share/sddm/scripts/Xsetup.bak']

class Refused(RuntimeError):
    pass

def digest(data):
    return hashlib.sha256(data).hexdigest()

def canonical_json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

class Runner:
    def run(self, args, timeout=1800, check=True):
        env = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'HOME': '/root', 'LC_ALL': 'C'}
        p = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           env=env, timeout=timeout)
        if check and p.returncode:
            raise Refused('Falha em ' + ' '.join(args) + ': ' + (p.stderr + p.stdout)[-8000:])
        return p

class Platform:
    def __init__(self, root=Path('/'), runner=None, kernel=None, arch=None):
        self.root = Path(root)
        self.runner = runner or Runner()
        self.kernel = kernel or os.uname().release
        self.arch = arch or os.uname().machine
    def path(self, path):
        return self.root / str(path).lstrip('/')
    def installed_metadata(self, path):
        """Native ownership/mode; test platforms may model a virtual root.

        Production still requires uid 0 in app_plan. The CLI always creates
        this native Platform, never the test subclass or a simulated root.
        """
        target = self.path(path)
        if target.is_symlink() or not target.is_file(): return None
        info = target.stat()
        return {'uid': info.st_uid, 'mode': stat.S_IMODE(info.st_mode)}
    def read(self, path):
        try:
            return self.path(path).read_text().strip()
        except (OSError, UnicodeError):
            return ''
    def tool(self, name):
        if self.root != Path('/'):
            for base in ['/usr/bin', '/usr/sbin', '/bin', '/sbin']:
                if self.path(base + '/' + name).is_file(): return str(self.path(base + '/' + name))
            return None
        return shutil.which(name, path='/usr/sbin:/usr/bin:/sbin:/bin')
    def run(self, name, *args, check=True, timeout=1800):
        tool = self.tool(name)
        if not tool: raise Refused('Dependência ausente: ' + name)
        return self.runner.run([tool, *map(str, args)], timeout=timeout, check=check)
    def fingerprint(self, path):
        p = self.path(path)
        if p.is_symlink(): return 'symlink:' + os.readlink(p)
        if not p.exists(): return 'absent'
        if not p.is_file(): return 'not-a-file'
        h = hashlib.sha256()
        try:
            with p.open('rb') as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b''): h.update(chunk)
        except OSError:
            return 'unreadable'
        return h.hexdigest()
    def distro(self):
        text = self.read('/etc/os-release')
        return dict(re.findall(r'^([A-Z_]+)=["\']?([^\n"\']*)', text, re.M)).get('ID', 'unknown')
    def integration(self):
        hook = self.read('/etc/pacman.d/hooks/90-mkinitcpio-install.hook')
        has_dracut = self.path('/usr/share/libalpm/hooks/90-dracut-install.hook').exists()
        if re.search(r'^\s*Exec\s*=\s*/usr/share/libalpm/scripts/limine-mkinitcpio-install\s*$', hook, re.M) and self.tool('limine-mkinitcpio'):
            return {'provider': 'limine-mkinitcpio', 'dracut_hook': has_dracut,
                    'evidence': '/etc/pacman.d/hooks/90-mkinitcpio-install.hook'}
        presets = list(self.path('/etc/mkinitcpio.d').glob('*.preset'))
        if self.tool('mkinitcpio') and presets and not self.tool('limine-mkinitcpio') and not has_dracut:
            return {'provider': 'mkinitcpio', 'dracut_hook': False, 'evidence': 'presets; sem integração concorrente detectada'}
        return {'provider': 'unknown', 'dracut_hook': has_dracut, 'evidence': 'integração não identificada com segurança'}
    def mount_context(self):
        if not self.path('/boot').is_dir(): raise Refused('Destino /boot indisponível.')
        result=self.run('findmnt','--json','--target',self.path('/boot'),
                        '--output','TARGET,SOURCE,FSTYPE,OPTIONS',timeout=15)
        try:
            mounts=json.loads(result.stdout)['filesystems']
            if len(mounts)!=1: raise ValueError('montagem ambígua')
            mount=mounts[0]
            if not all(isinstance(mount.get(x),str) and mount[x] for x in ['target','source','fstype','options']):
                raise ValueError('metadados incompletos')
        except (ValueError,KeyError,TypeError) as e:
            raise Refused('Não foi possível confirmar a montagem de /boot: '+str(e))
        if 'rw' not in mount['options'].split(','): raise Refused('Destino de inicialização somente leitura; manutenção recusada.')
        return mount
    def boot_context(self):
        paths={'/etc/default/limine','/etc/mkinitcpio.conf','/etc/machine-id','/boot/limine.conf',
               '/etc/pacman.d/hooks/90-mkinitcpio-install.hook','/usr/share/libalpm/scripts/limine-mkinitcpio-install',
               '/usr/lib/limine/limine-common-functions'}
        for directory,pattern in [('/etc/mkinitcpio.conf.d','*.conf'),('/etc/mkinitcpio.d','*.preset'),
                                  ('/etc/dkms/framework.conf.d','*.conf'),('/etc/boot/hooks/pre.d','*'),
                                  ('/etc/boot/hooks/post.d','*'),('/etc/initcpio/post','*'),('/usr/lib/initcpio/post','*')]:
            paths.update('/'+str(p.relative_to(self.root)) for p in self.path(directory).glob(pattern))
        paths.add('/etc/dkms/framework.conf')
        for tool in ['mkinitcpio','limine-mkinitcpio','limine-entry-tool','lsinitcpio','dkms']:
            path=self.tool(tool)
            if path: paths.add('/'+str(Path(path).relative_to(self.root)))
        return {'mount':self.mount_context(),'inputs':{p:self.fingerprint(p) for p in sorted(paths)},'external_hooks':self.external_boot_hooks()}
    def external_boot_hooks(self):
        hooks=[]
        directories=['/etc/initcpio/post','/usr/lib/initcpio/post']
        if self.integration()['provider']=='limine-mkinitcpio':directories+=['/etc/boot/hooks/pre.d','/etc/boot/hooks/post.d']
        for directory in directories:
            for p in sorted(self.path(directory).glob('*')):
                if not p.is_file() or not os.access(p,os.X_OK):continue
                if '/boot/hooks/' in directory and p.name.endswith('.disabled'):continue
                hooks.append('/'+str(p.relative_to(self.root)))
        return hooks
    def validate_boot_hooks(self):
        hooks=self.external_boot_hooks()
        if hooks:raise Refused('Hooks externos de boot/pós-geração ainda não validados; podem assinar/modificar EFI. Nenhuma sincronização será iniciada: '+', '.join(hooks))
    def boot_artifact(self, kernel):
        pkgbase = self.read('/usr/lib/modules/' + kernel + '/pkgbase')
        if not re.fullmatch(r'[a-zA-Z0-9_.+-]+', pkgbase):
            raise Refused('pkgbase não identificado para ' + kernel)
        provider = self.integration()['provider']
        if provider == 'limine-mkinitcpio':
            machine = self.read('/etc/machine-id')
            if not re.fullmatch('[a-f0-9]{32}', machine): raise Refused('machine-id inválido para integração Limine.')
            # UKI requires a separate verifier; never guess a regular image.
            config = self.read('/etc/default/limine')
            if re.search(r'^\s*ENABLE_UKI\s*=\s*["\']?yes', config, re.M):
                raise Refused('Manutenção UKI ainda sem verificador nesta beta. Nenhuma imagem será alterada.')
            return {'kernel': kernel, 'pkgbase': pkgbase,
                    'image': '/boot/' + machine + '/' + pkgbase + '/initramfs',
                    'kernel_image': '/boot/' + machine + '/' + pkgbase + '/vmlinuz'}
        if provider == 'mkinitcpio':
            preset = self.read('/etc/mkinitcpio.d/' + pkgbase + '.preset')
            m = re.search(r'^default_image=["\'](/[^"\'\n$]+)["\']\s*$', preset, re.M)
            if not m: raise Refused('Preset sem caminho literal verificável para ' + pkgbase)
            return {'kernel': kernel, 'pkgbase': pkgbase, 'image': m[1], 'kernel_image': '/boot/vmlinuz-' + pkgbase}
        raise Refused('Geração sensível bloqueada: integração desconhecida/ambígua.')
    def inspect_image(self, item):
        image = self.path(item['image'])
        if not image.is_file(): raise Refused('Imagem não encontrada: ' + item['image'])
        listing = self.run('lsinitcpio', '-l', image, timeout=120).stdout
        if not re.search(r'(^|[\s/])init(?:\s|$)', listing): raise Refused('Imagem sem /init confirmado: ' + item['image'])
        if item['kernel'] not in listing: raise Refused('Kernel não confirmado no conteúdo de ' + item['image'])
        if self.integration()['provider']=='limine-mkinitcpio':
            lines=self.read('/boot/limine.conf').splitlines()
            matches=[line for line in lines if re.match(r'^\s*module_path\s*:',line,re.I)
                     and item['image'][len('/boot'):] + '#' in line]
            if not matches: raise Refused('Entrada Limine com hash não identificada para '+item['image'])
            b2=hashlib.blake2b()
            with image.open('rb') as f:
                for chunk in iter(lambda:f.read(1024*1024),b''): b2.update(chunk)
            if not any(re.search(r'#'+b2.hexdigest()+r'(?:[\s"\']|$)',line) for line in matches):
                raise Refused('Hash da entrada Limine não confere com a imagem: '+item['image'])
        return listing
    def verify_boot(self, items):
        verified = []
        for item in items:
            self.inspect_image(item)
            original = '/usr/lib/modules/' + item['kernel'] + '/vmlinuz'
            if self.fingerprint(original) in ['absent', 'unreadable'] or self.fingerprint(original) != self.fingerprint(item['kernel_image']):
                raise Refused('Kernel publicado não confere: ' + item['kernel_image'])
            verified.append({**item, 'sha256': self.fingerprint(item['image'])})
        return verified
    def regenerate(self, items):
        provider = self.integration()['provider']
        self.validate_boot_hooks()
        mount=self.mount_context()
        stamps={x['image']:(self.path(x['image']).stat().st_mtime_ns,self.path(x['image']).stat().st_size,self.fingerprint(x['image'])) for x in items}
        needed=sum(self.path(x['image']).stat().st_size for x in items)+64*1024*1024
        if shutil.disk_usage(self.path('/boot')).free < needed:
            raise Refused('Espaço livre insuficiente no destino das imagens; nenhuma geração iniciada.')
        if provider == 'limine-mkinitcpio':
            self.run('limine-mkinitcpio', *[x['pkgbase'] for x in items])
        elif provider == 'mkinitcpio':
            for item in items: self.run('mkinitcpio', '-p', item['pkgbase'])
        else: raise Refused('Integração de initramfs não suportada.')
        if self.mount_context()!=mount: raise Refused('Montagem de /boot mudou durante a geração; publicação não confirmada.')
        verified=self.verify_boot(items)
        for item in items:
            p=self.path(item['image'])
            after=(p.stat().st_mtime_ns,p.stat().st_size,self.fingerprint(item['image']))
            if after==stamps[item['image']]:
                raise Refused('Gerador retornou, mas não confirmou publicação da imagem: '+item['image'])
        return verified

# No image generator is invoked by doctor/plan. Reading an image is optional
# for doctor, mandatory for maintenance that relies on its contents.
def doctor(system, detailed=True):
    s = system
    dkms = s.run('dkms', 'status', check=False, timeout=30) if s.tool('dkms') else None
    report = {'app': APP_VERSION, 'distro': s.distro(), 'kernel': s.kernel, 'arch': s.arch,
            'vendor': s.read('/sys/class/dmi/id/sys_vendor'), 'model': s.read('/sys/class/dmi/id/product_name'),
            'driver_loaded': s.read('/sys/module/acer_wmi/version') or 'sem versão confirmada',
            'integration': s.integration(), 'dkms': (dkms.stdout + dkms.stderr) if dkms else 'ausente',
            'battery_module': s.path('/sys/module/acer_wmi_battery').exists(),
            'tools': {x: bool(s.tool(x)) for x in ['dkms', 'lsinitcpio', 'mkinitcpio', 'limine-mkinitcpio', 'dracut', 'python3']}}

    if detailed:
        report['pwm'] = []
        for directory in sorted(s.path('/sys/class/hwmon').glob('hwmon*')):
            if (directory/'name').is_file() and (directory/'name').read_text().strip()=='acer':
                for i in range(1,5):
                    prefix='/sys/class/hwmon/'+directory.name+'/'
                    if s.path(prefix+'pwm'+str(i)).exists():
                        report['pwm'].append({'channel':i,'pwm':s.read(prefix+'pwm'+str(i)),
                            'enable':s.read(prefix+'pwm'+str(i)+'_enable'),'rpm':s.read(prefix+'fan'+str(i)+'_input')})
        report['battery_health_mode']=s.read('/sys/bus/wmi/drivers/acer-wmi-battery/health_mode') or 'não disponível'
        report['services']={}
        if s.tool('systemctl'):
            for unit in ['power-profiles-daemon.service','acer-battery-health.service']:
                p=s.run('systemctl','show',unit,'-p','LoadState','-p','ActiveState','-p','SubState',check=False,timeout=15)
                report['services'][unit]=(p.stdout+p.stderr).strip()
        if s.tool('modinfo'):
            report['driver_selected']=s.run('modinfo','-k',s.kernel,'-n','acer_wmi',check=False,timeout=15).stdout.strip()
    return report

def seal(plan):
    plan['id'] = digest(canonical_json(plan).encode())
    return plan

def tree_digest(path):
    path = Path(path)
    if not path.is_dir() or path.is_symlink(): raise Refused('Árvore de fontes inválida.')
    result = {}
    for p in sorted(path.rglob('*')):
        if p.is_symlink(): raise Refused('Link simbólico na árvore de fontes: ' + str(p))
        if p.is_file(): result[str(p.relative_to(path))] = digest(p.read_bytes())
    return digest(canonical_json(result).encode())

def source_trusted(path):
    path = Path(path)
    # Resolve intermediate /lib -> /usr/lib on merged-usr systems, then check
    # every real ancestor. Sysfs ownership is handled by the C++ helper instead.
    if path.is_symlink(): raise Refused('Link simbólico inesperado: ' + str(path))
    real = path.resolve()
    for p in [real, *real.parents]:
        st = p.stat()
        if st.st_uid != 0 or st.st_mode & 0o022:
            raise Refused('Caminho sem propriedade/permissões confiáveis: ' + str(p))
    return real

class Transaction:
    def __init__(self, system, plan):
        self.s = system
        base = self.s.path('/var/lib/opensense/transactions')
        if self.s.root==Path('/'):
            source_trusted(next((x for x in [base,*base.parents] if x.exists()),Path('/')))
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.s.root==Path('/'):source_trusted(base)
        self.directory = base / (time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:12])
        self.directory.mkdir(mode=0o700)
        self.data = {'plan': plan, 'state': 'started', 'steps': [], 'files': {}}
        self.save()
    def save(self):
        tmp = self.directory/'journal.tmp'
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2)+'\n')
        os.chmod(tmp, 0o600)
        tmp.replace(self.directory/'journal.json')
    def mark(self, step, **extra):
        self.data['steps'].append({'step': step, **extra}); self.save()
    def backup(self, path):
        if path in self.data['files']: return
        p = self.s.path(path)
        if p.is_symlink() or (p.exists() and not p.is_file()): raise Refused('Destino não regular: ' + path)
        if p.exists():
            name = 'backup-' + str(len(self.data['files']))
            shutil.copyfile(p, self.directory/name)
            os.chmod(self.directory/name, 0o600)
            self.data['files'][path] = {'backup': name, 'mode': stat.S_IMODE(p.stat().st_mode)}
        else: self.data['files'][path] = {'backup': None}
        self.save()
    def write(self, path, data, mode=0o644):
        self.backup(path)
        p = self.s.path(path); p.parent.mkdir(parents=True, exist_ok=True)
        if self.s.root == Path('/'): source_trusted(p.parent)
        tmp = p.parent/('.opensense-' + uuid.uuid4().hex)
        try:
            with tmp.open('xb') as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
            os.chmod(tmp, mode); tmp.replace(p)
        finally: tmp.unlink(missing_ok=True)
        self.mark('write', path=path, sha256=digest(data))
    def remove(self, path):
        self.backup(path)
        p = self.s.path(path)
        if p.exists(): p.unlink()
        self.mark('remove', path=path)
    def restore(self):
        failures=[]
        for path, entry in reversed(list(self.data['files'].items())):
            try:
                p=self.s.path(path)
                if p.is_symlink(): raise Refused('Destino mudou para symlink')
                if entry['backup']:
                    data=(self.directory/entry['backup']).read_bytes()
                    self.write(path,data,entry['mode'])
                else: p.unlink(missing_ok=True)
            except Exception as e: failures.append(path+': '+str(e))
        self.mark('restore-files', failures=failures)
        return failures
    def finish(self, state, error=''):
        self.data.update(state=state, error=error); self.save()

@contextlib.contextmanager
def maintenance_lock(s):
    path=s.path('/run/opensense-maintenance.lock'); path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise Refused('Outra manutenção está em andamento.')
        if s.path('/var/lib/pacman/db.lck').exists(): raise Refused('Transação do pacman detectada. Aguarde; o lock não será removido.')
        yield
    finally: os.close(fd)

def driver_plan(s, action, source):
    errors=[]; warnings=[]; changes=[]
    facts=doctor(s, detailed=False)
    if action not in ['install','remove']: raise Refused('Ação inválida.')
    if action=='install' and (facts['vendor']!='Acer' or facts['model']!='Nitro ANV15-51' or s.arch!='x86_64'): errors.append('Driver restrito ao Nitro ANV15-51 x86_64.')
    if action=='install' and not re.match(r'^7[.]3[.]',s.kernel): errors.append('Kernel fora da série 7.3.x; mantenha o módulo da distribuição.')
    if action=='install' and facts['distro'] not in ['cachyos','arch']: errors.append('Manutenção do driver validada apenas para layout Arch/CachyOS nesta beta.')
    if s.path('/var/lib/pacman/db.lck').exists(): errors.append('Pacman ocupado; aguarde sem remover o lock.')
    for name in ['dkms','make','modinfo','depmod','lsinitcpio','findmnt']:
        if not s.tool(name): errors.append('Dependência ausente: '+name)
    if action=='install' and re.search(r'\[(integrity|confidentiality)\]',s.read('/sys/kernel/security/lockdown')): errors.append('Lockdown ativo; fluxo de assinatura não suportado.')
    if action=='install' and any(s.path('/sys/module').glob('linuwu*')): errors.append('Linuwu-Sense carregado: conflito não resolvido.')
    dkms_configs=[s.path('/etc/dkms/framework.conf'),*s.path('/etc/dkms/framework.conf.d').glob('*.conf')]
    for file in dkms_configs:
        if file.is_file():
            for line in file.read_text(errors='replace').splitlines():
                if re.match(r'^\s*(post_transaction|modprobe_on_install)\s*=',line) and not re.search(r'=\s*(?:["\']{2}|false)?\s*(?:#.*)?$',line):
                    errors.append('Callback/carregamento automático DKMS precisa de revisão: '+str(file))
    source_hash=tree_digest(source)
    installed_tree=s.path('/usr/src/'+DRIVER+'-'+DRIVER_VERSION)
    existing_hash=tree_digest(installed_tree) if installed_tree.exists() else 'absent'
    if existing_hash not in ['absent',source_hash]: errors.append('Fontes da versão 0.1.0 diferentes: não serão sobrescritas.')
    status=facts['dkms']
    exact=re.search(r'^'+re.escape(DRIVER+'/'+DRIVER_VERSION+', '+s.kernel+', '+s.arch)+r': installed(?:\s|$)',status,re.M)
    other=re.findall(r'^(acer-wmi[^/]*[^\n]*)',status,re.M)
    if any(x.startswith('acer-wmi') and not x.startswith(('acer-wmi-battery/',DRIVER+'/'+DRIVER_VERSION)) for x in other): errors.append('Outro empacotamento Acer WMI em DKMS precisa ser revisado.')
    origin=s.run('modinfo','-k',s.kernel,'-n','acer_wmi',check=False,timeout=30).stdout.strip() if s.tool('modinfo') else ''
    if action=='install' and exact and '/updates/dkms/acer-wmi.ko' not in origin: errors.append('Registro DKMS existe, mas o módulo externo não está selecionado; revisão necessária.')
    if action=='install' and exact and s.tool('modinfo'):
        selected_version=s.run('modinfo','-k',s.kernel,'-F','version','acer_wmi',check=False,timeout=30).stdout.strip()
        if selected_version!=DRIVER_VERSION: errors.append('Versão selecionada de acer_wmi diferente de 0.1.0; revisão necessária.')
    if action=='install' and 'updates/' in origin and not exact: errors.append('acer_wmi externo sem associação DKMS exata ao kernel.')
    if action=='install':
        if not s.path('/lib/modules/'+s.kernel+'/build/Module.symvers').is_file(): errors.append('Headers/Module.symvers ausentes para o kernel atual.')
        config=s.read('/lib/modules/'+s.kernel+'/build/.config')
        tools=['clang','ld.lld','llvm-ar','llvm-nm','llvm-objcopy'] if 'CONFIG_CC_IS_CLANG=y' in config else ['gcc']
        for tool in tools:
            if not s.tool(tool): errors.append('Toolchain ausente: '+tool)
    configs={x:s.fingerprint(x) for x in OWN_CONFIGS}
    managed=[]
    for path in OWN_CONFIGS:
        p=s.path(path)
        if p.is_symlink(): errors.append('Configuração em symlink exige revisão: '+path)
        if p.exists() and MARKER in s.read(path).splitlines(): managed.append(path)
    # Preserve global settings on install. New installs rely on the exact DMI
    # quirk in the driver, never silently add global options or boot loading.
    if action=='install' and not exact:
        if re.search(r'acer[-_]wmi[.](predator_v4|force_series|force_caps)=',s.read('/proc/cmdline')):
            errors.append('Parâmetros acer_wmi explícitos na linha de boot exigem revisão; nenhuma edição automática será feita.')
        if '/kernel/drivers/platform/x86/acer-wmi.ko' not in origin:
            errors.append('Origem do módulo da distribuição não reconhecida: '+origin)
        for f in s.path('/etc/modprobe.d').glob('*.conf'):
            text=f.read_text(errors='replace')
            if re.search(r'^\s*(blacklist|install)\s+acer[-_]wmi\b',text,re.M) or re.search(r'\bpredator_v4\s*=\s*1',text):
                errors.append('Configuração existente de acer_wmi requer revisão: '+str(f))
        changes=['registrar/compilar/instalar DKMS para '+s.kernel,'recalcular dependências somente do kernel alvo']
    if action=='remove' and (DRIVER+'/'+DRIVER_VERSION+', ' in status or managed):
        changes=['remover DKMS 0.1.0 dos kernels registrados','remover somente configurações com marcador OpenSense']
    noop=not changes
    if noop:
        errors=[e for e in errors if not e.startswith(('Dependência ausente:', 'Toolchain ausente:', 'Headers/Module.symvers'))]
    items=[]; needs_sync=False; context=None
    if not noop:
        try: context=s.boot_context()
        except Refused as e: errors.append(str(e))
        kernels=[s.kernel]
        if action=='remove':
            kernels=sorted(set(re.findall(re.escape(DRIVER+'/'+DRIVER_VERSION)+r', ([^,]+),',status)))
            if managed: kernels=sorted({*kernels,*[p.name for p in s.path('/usr/lib/modules').glob('*') if p.is_dir()]})
        for kernel in kernels:
            try:
                item=s.boot_artifact(kernel); s.verify_boot([item]); listing=s.inspect_image(item)
                item['before_sha256']=s.fingerprint(item['image']); items.append(item)
                needs_sync=needs_sync or 'acer-wmi.ko' in listing or bool(action=='remove' and managed)
            except Refused as e: errors.append(str(e))
        if needs_sync:
            warnings.append('Imagens precisam de sincronização explícita e verificação por kernel; hooks externos podem ter efeitos adicionais.')
            try:s.validate_boot_hooks()
            except Refused as e:errors.append(str(e))
        if facts['integration']['dracut_hook']: warnings.append('Hook dracut presente; esta operação direta não é uma transação pacman e não o dispara por si só.')
    if managed: warnings.append('Configuração global preexistente reconhecida; instalação a preserva. Remoção afeta também os outros kernels.')
    plan={'type':'driver','action':action,'version':DRIVER_VERSION,'kernel':s.kernel,'facts':facts,
          'origin':origin,'source_sha256':source_hash,'existing_source_sha256':existing_hash,'configs':configs,
          'managed':managed,'changes':changes,'noop':noop,'needs_sync':needs_sync,'images':items,'boot_context':context,
          'errors':sorted(set(errors)),'warnings':warnings}
    return seal(plan)

def check_plan(plan, expected):
    if plan['id']!=expected: raise Refused('O estado mudou desde o plano. Gere e revise um novo plano.')
    if plan.get('errors'): raise Refused('; '.join(plan['errors']))

def driver_apply(s, action, source, expected, sync=False):
    with maintenance_lock(s):
        plan=driver_plan(s,action,source);check_plan(plan,expected)
        if plan['noop']: return {'state':'unchanged','message':'Driver já corresponde ao pedido. Nenhuma manutenção executada.'}
        if plan['needs_sync'] and not sync: raise Refused('O plano exige sincronizar imagens. Autorize com --sync-boot após revisar o plano.')
        tx=Transaction(s,plan); new_registration=False; removed=False
        try:
            if action=='install':
                destination=s.path('/usr/src/'+DRIVER+'-'+DRIVER_VERSION)
                if not destination.exists():
                    shutil.copytree(source,destination,symlinks=False)
                    for path in [destination,*destination.rglob('*')]: os.chmod(path,0o755 if path.is_dir() else 0o644)
                    if tree_digest(destination)!=plan['source_sha256']: raise Refused('Cópia de fontes não confere.')
                    tx.mark('source-copied')
                if DRIVER+'/'+DRIVER_VERSION not in plan['facts']['dkms']:
                    tx.mark('registration-started')
                    s.run('dkms','add','-m',DRIVER,'-v',DRIVER_VERSION);new_registration=True
                s.run('dkms','build','-m',DRIVER,'-v',DRIVER_VERSION,'-k',s.kernel);tx.mark('built')
                tx.mark('install-started');s.run('dkms','install','-m',DRIVER,'-v',DRIVER_VERSION,'-k',s.kernel);tx.mark('installed')
                s.run('depmod','-a',s.kernel)
                selected=s.run('modinfo','-k',s.kernel,'-n','acer_wmi').stdout.strip()
                version=s.run('modinfo','-k',s.kernel,'-F','version','acer_wmi').stdout.strip()
                if '/updates/dkms/acer-wmi.ko' not in selected or version!=DRIVER_VERSION: raise Refused('Seleção do módulo instalado não confirmada.')
                status=s.run('dkms','status').stdout
                if not re.search(r'^'+re.escape(DRIVER+'/'+DRIVER_VERSION+', '+s.kernel+', '+s.arch)+r': installed(?:\s|$)',status,re.M):
                    raise Refused('Registro instalado do DKMS não confirmado.')
            else:
                if DRIVER+'/'+DRIVER_VERSION in plan['facts']['dkms']:
                    tx.mark('remove-started')
                    s.run('dkms','remove','-m',DRIVER,'-v',DRIVER_VERSION,'--all');removed=True;tx.mark('dkms-removed')
                    remaining=s.run('dkms','status').stdout
                    if re.search(r'^'+re.escape(DRIVER+'/'+DRIVER_VERSION)+r'[:,]',remaining,re.M):
                        raise Refused('DKMS retornou, mas ainda há registros desta versão; remoção não confirmada.')
                for path in plan['managed']:tx.remove(path)
                for kernel in sorted({x['kernel'] for x in plan['images']}):
                    s.run('depmod','-a',kernel)
                    selected=s.run('modinfo','-k',kernel,'-n','acer_wmi').stdout.strip()
                    if '/kernel/drivers/platform/x86/acer-wmi.ko' not in selected:
                        raise Refused('Módulo da distribuição não confirmado após a remoção: '+kernel)
            if plan['needs_sync']:
                tx.mark('boot-sync-started')
                verified=s.regenerate(plan['images']);tx.mark('boot-verified',images=verified)
            tx.finish('complete')
            return {'state':'complete','journal':str(tx.directory/'journal.json'),'message':'Estado em disco confirmado. O módulo carregado não foi descarregado. Consulte o guia antes de reiniciar.'}
        except Exception as e:
            failures=tx.restore()
            # Revert only registration/install created by this attempt; never
            # remove a preexisting version/installation to "roll back" a build.
            if action=='install' and any(x['step']=='install-started' for x in tx.data['steps']):
                try:
                    now=s.run('dkms','status','-m',DRIVER,'-v',DRIVER_VERSION,'-k',s.kernel).stdout
                    if ': installed' in now:s.run('dkms','uninstall','-m',DRIVER,'-v',DRIVER_VERSION,'-k',s.kernel)
                    s.run('depmod','-a',s.kernel)
                except Exception as rollback:failures.append(str(rollback))
            if new_registration:
                try:s.run('dkms','remove','-m',DRIVER,'-v',DRIVER_VERSION,'--all')
                except Exception as rollback:failures.append(str(rollback))
            partial=removed or any(x['step'] in ['remove-started','boot-sync-started'] for x in tx.data['steps']) or bool(failures)
            if not new_registration and any(x['step']=='registration-started' for x in tx.data['steps']):partial=True
            tx.mark('rollback', failures=failures)
            tx.finish('partial-recovery-required' if partial else 'failed-restored',str(e))
            raise Refused(str(e)+' Diário: '+str(tx.directory/'journal.json')+(' Estado parcial: não reinicie até revisar a recuperação.' if partial else ' Arquivos gerenciados restaurados; fontes podem permanecer para auditoria.'))

APP_FILES = {'/usr/local/bin/opensense':0o755, '/usr/local/libexec/opensense-helper':0o755,
 '/usr/local/libexec/opensense-fan-helper':0o755, '/usr/local/libexec/opensense-maintenance.py':0o755,
 '/usr/local/libexec/opensense-power-helper':0o755,
 '/usr/share/polkit-1/actions/org.opensense.cooling.policy':0o644,
 '/usr/local/share/applications/opensense.desktop':0o644,
 '/usr/local/share/icons/hicolor/scalable/apps/opensense.svg':0o644}

def app_plan(s, stage):
    stage=Path(stage)
    files={}
    for name in APP_FILES:
        source=stage/name.lstrip('/')
        if not source.is_file() or source.is_symlink():raise Refused('Estágio incompleto: '+name)
        for parent in source.parents:
            if parent==stage.parent:break
            if parent.is_symlink():raise Refused('Symlink no estágio: '+str(parent))
        metadata=s.installed_metadata(name)
        files[name]={'source':digest(source.read_bytes()),'before':s.fingerprint(name),
                    'permissions_ok':bool(metadata and metadata['uid']==0 and metadata['mode']==APP_FILES[name])}
    return seal({'type':'application','version':APP_VERSION,'files':files,
                 'changes':[p for p,x in files.items() if x['source']!=x['before'] or not x['permissions_ok']],
                 'noop':all(x['source']==x['before'] and x['permissions_ok'] for x in files.values()) and s.path('/var/lib/opensense/install-manifest.json').exists(),'errors':[]})

def app_install(s, stage, expected):
    with maintenance_lock(s):
        plan=app_plan(s,stage);check_plan(plan,expected)
        if plan['noop']:return {'state':'unchanged','message':'Arquivos já atualizados; nenhuma cópia necessária.'}
        tx=Transaction(s,plan)
        try:
            for path in plan['changes']:
                data=(Path(stage)/path.lstrip('/')).read_bytes()
                if digest(data)!=plan['files'][path]['source']:raise Refused('Estágio mudou durante a cópia.')
                tx.write(path,data,APP_FILES[path])
                if s.fingerprint(path)!=plan['files'][path]['source']:raise Refused('Cópia não confirmada: '+path)
            tx.write('/var/lib/opensense/install-manifest.json', (json.dumps({'version':APP_VERSION,'files':{k:v['source'] for k,v in plan['files'].items()}},indent=2)+'\n').encode(),0o600)
            tx.finish('complete')
            return {'state':'complete','journal':str(tx.directory/'journal.json'),'message':'Aplicativo instalado. Driver e imagens não foram alterados.'}
        except Exception as e:
            failures=tx.restore();tx.finish('partial-recovery-required' if failures else 'failed-restored',str(e))
            raise Refused(str(e)+' Reversão: '+('falhas '+str(failures) if failures else 'arquivos anteriores restaurados')+' Diário: '+str(tx.directory/'journal.json'))

def app_remove_plan(s):
    text=s.read('/var/lib/opensense/install-manifest.json')
    if not text:raise Refused('Manifesto ausente. Nenhum arquivo será removido; consulte a migração de versões antigas.')
    manifest=json.loads(text);files=manifest.get('files',{})
    if set(files) not in (set(APP_FILES), set(APP_FILES)-{'/usr/local/libexec/opensense-power-helper'}):
        raise Refused('Manifesto inesperado; revisão manual necessária.')
    changed=[p for p,sha in files.items() if s.fingerprint(p) not in ['absent',sha]]
    return seal({'type':'app-remove','files':files,'preserved':changed,
        'changes':[p for p in files if p not in changed and s.path(p).exists()],
        'errors':[],'fan_note':'Selecione Automático e encerre o aplicativo antes de remover os auxiliares.'})

def app_remove(s,expected):
    with maintenance_lock(s):
        plan=app_remove_plan(s);check_plan(plan,expected)
        if not plan['changes']:return {'state':'unchanged','preserved':plan['preserved']}
        # A loaded PWM backend in Manual/unknown requires a normal Auto action
        # through the installed helper; uninstallation never writes raw sysfs.
        for directory in s.path('/sys/class/hwmon').glob('hwmon*'):
            if (directory/'name').is_file() and (directory/'name').read_text().strip()=='acer':
                for file in directory.glob('pwm*_enable'):
                    if file.read_text().strip()!='2':raise Refused('Retorne todos os canais ao Automático antes de desinstalar.')
        linuwu=s.path('/sys/module/linuwu_sense/drivers/platform:acer-wmi/acer-wmi')
        for file in linuwu.glob('*_sense/fan_speed'):
            if file.read_text().strip()!='0,0':raise Refused('Retorne Linuwu-Sense ao Automático antes de desinstalar.')
        tx=Transaction(s,plan)
        try:
            for path in plan['changes']:tx.remove(path)
            if not plan['preserved']:tx.remove('/var/lib/opensense/install-manifest.json')
            tx.finish('complete')
            return {'state':'complete','preserved':plan['preserved'],'journal':str(tx.directory/'journal.json')}
        except Exception as e:
            failures=tx.restore();tx.finish('partial-recovery-required' if failures else 'failed-restored',str(e));raise

def envy_module_path(s):
    candidates=list(s.path('/usr/lib').glob('python*/site-packages/envycontrol.py'))
    candidates=[p for p in candidates if p.is_file()]
    if len(candidates)!=1:raise Refused('Módulo EnvyControl não identificado unicamente.')
    p=candidates[0]
    if s.root==Path('/'):source_trusted(p)
    if digest(p.read_bytes())!=ENVY_SHA:raise Refused('Implementação EnvyControl ainda não validada por esta beta. Consulta e monitoramento continuam disponíveis; nenhuma troca enviada.')
    return p

def gpu_plan(s,mode):
    if mode not in ['hybrid','integrated']:raise Refused('Modo gráfico inválido.')
    errors=[];items=[];context=None
    try:module=envy_module_path(s)
    except Refused as e:errors.append(str(e));module=None
    if s.integration()['provider']=='unknown':errors.append('Integração de imagens desconhecida/ambígua; troca gráfica bloqueada antes de escrever.')
    if s.distro() not in ['arch','cachyos']:errors.append('Adaptador gráfico validado apenas para Arch/CachyOS nesta beta.')
    try: context=s.boot_context()
    except Refused as e: errors.append(str(e))
    try:s.validate_boot_hooks()
    except Refused as e:errors.append(str(e))
    if s.path('/var/lib/pacman/db.lck').exists():errors.append('Pacman ocupado.')
    if s.read('/sys/class/dmi/id/sys_vendor')!='Acer':errors.append('Troca gráfica desta beta requer o ambiente Acer validado.')
    gpus=[]
    for device in sorted(s.path('/sys/bus/pci/devices').glob('*')):
        base='/sys/bus/pci/devices/'+device.name+'/'
        try:
            if int(s.read(base+'class'),16)>>16!=3:continue
        except ValueError:continue
        gpus.append({'slot':device.name,'vendor':s.read(base+'vendor'),'device':s.read(base+'device')})
    if not any(x['vendor']=='0x10de' for x in gpus) or not any(x['vendor'] in ['0x8086','0x1002'] for x in gpus):
        errors.append('Não foram confirmados os adaptadores NVIDIA e integrado necessários à troca gráfica.')
    for tool in ['lsinitcpio','systemctl']:
        if not s.tool(tool):errors.append('Dependência ausente: '+tool)
    # EnvyControl previously rebuilt all presets. Include all installed kernels,
    # but send only known package names to the distribution integration.
    for d in sorted(s.path('/usr/lib/modules').glob('*')):
        if not d.is_dir() or not (d/'vmlinuz').is_file():continue
        try:
            item=s.boot_artifact(d.name)
            s.verify_boot([item])
            items.append({**item,'before_sha256':s.fingerprint(item['image'])})
        except Refused as e:errors.append(str(e))
    if not items:errors.append('Nenhum conjunto kernel/imagem verificável.')
    before={p:s.fingerprint(p) for p in ENVY_FILES}
    for p in ENVY_FILES:
        f=s.path(p)
        if f.is_symlink() or (f.exists() and not f.is_file()):errors.append('Configuração gráfica não regular: '+p)
        if s.root==Path('/'):
            ancestor=f if f.exists() else next((x for x in f.parents if x.exists()),Path('/'))
            try:source_trusted(ancestor)
            except Refused as e:errors.append(str(e))
    service=s.run('systemctl','is-enabled','nvidia-persistenced.service',check=False,timeout=30).stdout.strip() if s.tool('systemctl') else ''
    plan={'type':'gpu','mode':mode,'module_sha256':digest(module.read_bytes()) if module else None,
          'integration':s.integration(),'boot_context':context,'kernel':s.kernel,'gpus':gpus,'images':items,'files':before,'service_before':service,
          'changes':['configuração EnvyControl '+mode,'configurações gráficas/udev/módulos conhecidas',
                     'estado do nvidia-persistenced, se a unidade existir',
                     'sincronização e inspeção de imagens pela integração identificada'],
          'warnings':['Requer reinício após conclusão confirmada; monitores ligados à NVIDIA podem ficar indisponíveis em integrado.',
                      'A integração gera imagens e pode atualizar entradas/hashes em /boot/limine.conf; hooks de construção mkinitcpio e ferramentas locais continuam sendo código administrativo do sistema.'],
          'errors':sorted(set(errors))}
    plan['display']='Modo: '+mode+'\nIntegração: '+plan['integration']['provider']+'\nKernels: '+', '.join(x['kernel'] for x in items)+'\n\n'+'\n'.join(plan['changes'])+'\nArquivos a preservar em backup: \n'+'\n'.join(ENVY_FILES)+'\n\n'+'\n'.join(plan['warnings'])
    return seal(plan)

def gpu_apply(s,mode,expected):
    with maintenance_lock(s):
        plan=gpu_plan(s,mode);check_plan(plan,expected)
        tx=Transaction(s,plan);sync_started=False
        try:
            for path in ENVY_FILES:tx.backup(path)
            path=envy_module_path(s)
            # Load only the root-owned exact implementation reviewed in the
            # supplied diagnosis. Python is invoked with -I by the C++ helper.
            spec=importlib.util.spec_from_file_location('opensense_validated_envy',path)
            module=importlib.util.module_from_spec(spec)
            code=path.read_bytes()
            if digest(code)!=plan['module_sha256']:raise Refused('Módulo gráfico mudou antes da execução.')
            exec(compile(code,str(path),'exec'),module.__dict__)
            expected_paths={'BLACKLIST_PATH':'/etc/modprobe.d/blacklist-nvidia.conf',
              'UDEV_INTEGRATED_PATH':'/etc/udev/rules.d/50-remove-nvidia.rules','UDEV_PM_PATH':'/etc/udev/rules.d/80-nvidia-pm.rules',
              'XORG_PATH':'/etc/X11/xorg.conf','EXTRA_XORG_PATH':'/etc/X11/xorg.conf.d/10-nvidia.conf',
              'MODESET_PATH':'/etc/modprobe.d/nvidia.conf','SDDM_XSETUP_PATH':'/usr/share/sddm/scripts/Xsetup',
              'LIGHTDM_SCRIPT_PATH':'/etc/lightdm/nvidia.sh','LIGHTDM_CONFIG_PATH':'/etc/lightdm/lightdm.conf.d/20-nvidia.conf'}
            for key,path_value in expected_paths.items():
                if getattr(module,key,None)!=path_value:raise Refused('Contrato do EnvyControl mudou: '+key)
            def create(path,content,executable=False):
                if path not in ENVY_FILES:raise Refused('Destino gráfico inesperado: '+str(path))
                tx.write(path,content.encode(),0o755 if executable else 0o644)
            def cleanup():
                # Same cleanup targets as the validated implementation; errors
                # are fatal instead of merely logging and printing success.
                for path in ENVY_FILES:
                    if path in ['/usr/share/sddm/scripts/Xsetup','/usr/share/sddm/scripts/Xsetup.bak']:continue
                    if s.path(path).exists():tx.remove(path)
                backup=s.path('/usr/share/sddm/scripts/Xsetup.bak')
                if backup.exists():
                    tx.write('/usr/share/sddm/scripts/Xsetup',backup.read_bytes(),0o755)
                    tx.remove('/usr/share/sddm/scripts/Xsetup.bak')
            class SubprocessAdapter:
                DEVNULL=subprocess.DEVNULL
                def run(self,args,**kwargs):
                    if len(args)!=3 or args[0]!='systemctl' or args[1] not in ['enable','disable'] or args[2]!='nvidia-persistenced.service':
                        raise Refused('Comando externo inesperado do EnvyControl.')
                    state=plan['service_before']
                    if state not in ['enabled','disabled']:
                        tx.mark('service-unchanged',reason='ausente/static/masked; configuração preservada')
                        return subprocess.CompletedProcess(args,0,'','')
                    tx.mark('service',action=args[1])
                    p=s.run('systemctl',args[1],args[2])
                    actual=s.run('systemctl','is-enabled',args[2],check=False,timeout=30).stdout.strip()
                    if actual!=('enabled' if args[1]=='enable' else 'disabled'):
                        raise Refused('Estado do serviço NVIDIA não confirmado após a alteração.')
                    return p
            module.create_file=create;module.cleanup=cleanup;module.subprocess=SubprocessAdapter()
            def rebuild():
                nonlocal sync_started
                sync_started=True;tx.mark('boot-sync-started')
                verified=s.regenerate(plan['images']);tx.mark('boot-verified',images=verified)
            module.rebuild_initramfs=rebuild
            # hybrid/integrated do not need the bus-detection/cache side effects
            # of main()/CachedConfig. The switching implementation itself is kept.
            with contextlib.redirect_stdout(io.StringIO()) as messages:
                module.graphics_mode_switcher(mode,None,False,None,None,False)
            tx.mark('envy-output',text=messages.getvalue()[-12000:])
            if module.get_current_mode()!=mode:raise Refused('EnvyControl não confirmou a configuração solicitada.')
            tx.finish('complete')
            return {'state':'complete','message':'Configuração gráfica e imagens confirmadas. Reinicie quando estiver pronto.','journal':str(tx.directory/'journal.json')}
        except Exception as e:
            failures=tx.restore()
            if any(x['step']=='service' for x in tx.data['steps']):
                previous=plan['service_before']
                if previous in ['enabled','disabled']:
                    try:
                        s.run('systemctl','enable' if previous=='enabled' else 'disable','nvidia-persistenced.service')
                        actual=s.run('systemctl','is-enabled','nvidia-persistenced.service',check=False,timeout=30).stdout.strip()
                        if actual!=previous: raise Refused('Restauração do serviço NVIDIA não confirmada.')
                    except Exception as rollback:failures.append(str(rollback))
            # Rebuild restored graphics settings if generation was started; never
            # report a complete rollback merely because config files were copied.
            boot_restored=not sync_started
            if sync_started and not failures:
                try:s.regenerate(plan['images']);boot_restored=True
                except Exception as rollback:failures.append(str(rollback))
            state='failed-restored' if boot_restored and not failures else 'partial-recovery-required'
            tx.finish(state,str(e));tx.mark('rollback-result',failures=failures)
            raise Refused(str(e)+' Diário: '+str(tx.directory/'journal.json')+(' Configurações restauradas e sincronização confirmada.' if state=='failed-restored' else ' Recuperação parcial: não reinicie até revisar o diário e o guia.'))

def main(argv=None):
    parser=argparse.ArgumentParser(description='OpenSense: consulta/plano antes de manutenção explícita.')
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('doctor')
    sub.add_parser('app-remove-plan')
    p=sub.add_parser('app-remove');p.add_argument('--plan',required=True)
    for command in ['driver-plan','driver-apply']:
        p=sub.add_parser(command);p.add_argument('action',choices=['install','remove']);p.add_argument('--source',type=Path,required=True)
        if command=='driver-apply':p.add_argument('--plan',required=True);p.add_argument('--sync-boot',action='store_true')
    for command in ['app-plan','app-install']:
        p=sub.add_parser(command);p.add_argument('--stage',type=Path,required=True)
        if command=='app-install':p.add_argument('--plan',required=True)
    for command in ['gpu-plan','gpu-apply']:
        p=sub.add_parser(command);p.add_argument('mode',choices=['hybrid','integrated'])
        if command=='gpu-apply':p.add_argument('--plan',required=True)
    args=parser.parse_args(argv);s=Platform()
    try:
        if (args.command.endswith(('apply','install')) or args.command=='app-remove') and os.geteuid()!=0:raise Refused('Aplicação de plano exige autorização administrativa.')
        if args.command=='doctor':result=doctor(s)
        elif args.command=='app-remove-plan':result=app_remove_plan(s)
        elif args.command=='app-remove':result=app_remove(s,args.plan)
        elif args.command=='driver-plan':result=driver_plan(s,args.action,args.source)
        elif args.command=='driver-apply':result=driver_apply(s,args.action,args.source,args.plan,args.sync_boot)
        elif args.command=='app-plan':result=app_plan(s,args.stage)
        elif args.command=='app-install':result=app_install(s,args.stage,args.plan)
        elif args.command=='gpu-plan':result=gpu_plan(s,args.mode)
        else:result=gpu_apply(s,args.mode,args.plan)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 2 if result.get('errors') else 0
    except (Refused,OSError,subprocess.SubprocessError,ValueError) as e:
        print(str(e),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
