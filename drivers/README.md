# Driver opcional · acer-wmi-opensense 0.1.0

**A atualização 0.6.6 do aplicativo preserva o driver que já funciona. Não execute manutenção de driver por rotina.**

Os fontes, Makefile, Kbuild, patch e configuração DKMS 0.1.0 foram mantidos. O módulo resultante é `acer_wmi`; a adaptação DMI é específica do **Acer Nitro ANV15-51 x86_64, kernel 7.3.x**. Não é um driver universal. O funcionamento anterior foi relatado em 7.3.0-4-cachyos; os arquivos enviados também mostraram DKMS e PWM ativos em 7.3.1-1-cachyos. Esta beta não foi carregada no notebook durante sua preparação.

## Plano antes de instalar

Selecione Automático, feche o aplicativo e entre na raiz do projeto. Gerar o plano é uma consulta; sudo pode ser necessário para ler imagens em uma ESP restrita:

```bash
sudo bash drivers/install-driver.sh --plan
```

O JSON apresenta `errors`, `warnings`, `changes`, `noop`, `needs_sync` e `id`. Um plano com erros não é aplicado. `noop: true` indica que a instalação registrada já corresponde ao pedido; não recompila, não reinstala e não gera imagens.

Para uma instalação efetivamente necessária, revise o plano e substitua `ID_DO_PLANO` pelo `id` de 64 caracteres:

```bash
sudo bash drivers/install-driver.sh --apply ID_DO_PLANO
```

**Somente se o plano indicar `needs_sync: true`**, a aplicação exige autorização adicional explícita:

```bash
sudo bash drivers/install-driver.sh --apply ID_DO_PLANO --sync-boot
```

Mudança de configuração, imagem, montagem, fonte ou estado DKMS invalida o plano. Gere outro em vez de forçar. Não existe opção `--force` deste fluxo. `bash install.sh --driver-only` é um atalho para gerar o plano, sem aplicação automática.

## Pré-condições

São conferidos DMI, arquitetura, distribuição suportada (Arch/CachyOS), kernel, headers/Module.symvers, ferramentas de compilação correspondentes (GCC ou LLVM), DKMS, modinfo/depmod/lsinitcpio/findmnt, origem do módulo, fontes existentes, parâmetros de boot conflitantes, Linuwu, lockdown, lock pacman e callbacks DKMS. Configuração com callback de manutenção não reconhecido exige revisão antes da execução. Não se apaga lock nem se modifica uma opção para passar na verificação.

Headers devem corresponder ao kernel em execução. Os pacotes usuais são `base-devel`, `dkms`, headers do seu kernel e, para kernel compilado com Clang, `clang llvm lld`. O instalador não instala dependências nem faz atualização parcial. Kernels 6.18/7.4/outras séries não são habilitados removendo uma restrição.

## O que pode mudar

1. Fontes verificadas em `/usr/src/acer-wmi-opensense-0.1.0`; árvore diferente ou com symlinks não é sobrescrita.
2. Registro, build e instalação DKMS **somente para o kernel alvo**, usando o mecanismo normal de `updates/dkms`.
3. `depmod` do kernel alvo e confirmação da resolução/versão com modinfo.
4. Sincronização de imagens **somente se necessária**, porque a imagem contém acer-wmi ou uma remoção de configurações legadas afeta seu conteúdo; exige `--sync-boot`.
5. Diário e backups em `/var/lib/opensense/transactions/`.

**Não cria novas configurações modprobe.d/modules-load.** A identificação específica está no driver. Configurações globais antigas são preservadas ao instalar. Também não descarrega/recarrega módulo em uso, instala driver de bateria, manipula EFI/BootOrder, troca bootloader ou persiste velocidade Manual. O módulo em memória pode continuar sendo o anterior até uma inicialização posterior.

O formato regular de imagens e sua integração precisam ser verificáveis. UKI, dracut isolado, configuração ambígua ou imagem sem inspeção interrompem a operação. Veja [compatibilidade](../docs/COMPATIBILIDADE.md). Uma geração externa pode ter efeitos adicionais por hooks; seu sucesso é verificado além do código de saída, mas isso não prova que o próximo boot funcionará.

## Atualizações do kernel

DKMS mantém `AUTOINSTALL=yes`, `BUILD_EXCLUSIVE_KERNEL=^7[.]3[.]` e arquitetura x86_64. A recompilação nas atualizações é responsabilidade da integração DKMS da distribuição. Headers e série permitida não garantem compatibilidade com toda revisão. O LTS continua com o driver da distribuição; opções globais preexistentes ainda podem afetá-lo.

Quando houver suporte nativo equivalente validado para seu modelo, prefira-o e use o fluxo explícito de remoção deste módulo externo.

## Remover somente este driver

Primeiro retorne as ventoinhas ao Automático e feche a GUI:

```bash
sudo bash drivers/remove-driver.sh --plan
```

Revise e aplique com o ID exibido; acrescente `--sync-boot` somente quando exigido pelo plano:

```bash
sudo bash drivers/remove-driver.sh --apply ID_DO_PLANO
```

A remoção atinge os registros DKMS **acer-wmi-opensense/0.1.0**, e apenas os arquivos legados abaixo que contenham o marcador exato de propriedade OpenSense:

- `/etc/modprobe.d/zzzz-opensense-anv15-51.conf`
- `/etc/modules-load.d/opensense-anv15-51.conf`

A retirada dessas opções globais inclui no plano as imagens dos demais kernels instalados. As fontes são preservadas para auditoria. Módulo carregado, aplicativo e driver de bateria não são descarregados/removidos. Remover é permitido a partir de outro kernel para recuperação, desde que as imagens afetadas sejam verificáveis; não exige que o kernel em execução também seja 7.3.

## Falhas

Uma compilação malsucedida não elimina um registro DKMS anterior. Só registro/instalação criados pela tentativa são candidatos à reversão. Depois de uma falha durante remoção DKMS ou geração de imagens, **não se anuncia rollback completo**: o diário pode indicar `partial-recovery-required`. Não reinicie até conferir e recuperar as imagens pela integração real do sistema. Fontes podem permanecer mesmo quando a instalação falha.

Não carregue `.ko` avulso com `insmod`: dependências como sparse_keymap precisam ser resolvidas pelo mecanismo de módulos. Este fluxo não usa recarga em tempo real. Não distribua módulos compilados para outro kernel.

[Recuperação](../docs/RECUPERACAO.md) · [Validação no notebook](../docs/VALIDACAO_NO_NOTEBOOK.md)

## Origem e licença

Preserve a pasta completa, incluindo COPYING, ORIGEM.txt e avisos originais no fonte. Base Acer WMI do Linux; referência da adaptação ANV15-51 atribuída a Justin Vargas. O commit upstream exato da base fornecida não foi verificado; não se reivindica autoria de todo o driver. GPL-2.0-or-later, conforme os cabeçalhos. Veja [NOTICE.md](../NOTICE.md).

A sincronização de imagens e a troca de GPU também são recusadas quando há hooks executáveis externos de boot/pós-geração sem validação nesta beta. Eles são preservados. Consulte a seção de hooks em [compatibilidade](../docs/COMPATIBILIDADE.md).
