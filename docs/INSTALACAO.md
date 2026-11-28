# Instalação · 0.6.6 beta

## Aplicativo no CachyOS / Arch

Se faltarem dependências, instale pelos repositórios da distribuição:

```bash
sudo pacman -Syu --needed base-devel cmake qt6-base qt6-wayland polkit python
```

Não é necessário executar esse comando novamente se as dependências já estão instaladas. QtTest acompanha qt6-base no Arch. Se uma atualização do sistema trocar o kernel, use kernel e headers correspondentes antes de qualquer manutenção de driver. O instalador não chama pacman nem remove seu lock.

Extraia o pacote completo, entre na pasta que contém `install.sh` e feche a versão anterior, inclusive na bandeja:

```bash
bash install.sh --dry-run
bash install.sh
opensense
```

Execute como usuário comum. O script verifica ferramentas, compila e executa os testes antes de solicitar sudo para a cópia final. `--dry-run` apenas apresenta a intenção e procura ferramentas; não compila nem garante que Qt/headers serão encontrados pelo CMake. A instalação real valida esses itens no build.

A cópia final usa um estágio temporário, verifica hashes, registra backup dos arquivos substituídos e restaura arquivos em caso de falha capturada. **Somente o aplicativo é instalado. Não há DKMS, depmod, regeneração de imagens, alteração EFI, hooks, serviços ou configuração de driver nessa operação. Não requer reiniciar.**

O instalador transacional atende ao prefixo `/usr/local`. Compilar com outro prefixo via CMake é possível para desenvolvimento, mas não é suportado por `install.sh`/`uninstall.sh` desta beta.

## Arquivos gerenciados

| Arquivo | Função |
| --- | --- |
| /usr/local/bin/opensense | GUI |
| /usr/local/libexec/opensense-helper | Bateria e encaminhamento de planos de GPU |
| /usr/local/libexec/opensense-fan-helper | Ventoinhas, perfil Acer e políticas da CPU |
| /usr/local/libexec/opensense-power-helper | Proteção da bateria e energia da NVIDIA em tempo real |
| /usr/local/libexec/opensense-maintenance.py | Manutenção com planos e diário |
| /usr/share/polkit-1/actions/org.opensense.cooling.policy | Autorizações para controles de resfriamento e energia da sessão local ativa |
| /usr/local/share/applications/opensense.desktop | Atalho |
| /usr/local/share/icons/hicolor/scalable/apps/opensense.svg | Ícone |

Manifesto em `/var/lib/opensense/install-manifest.json`; diários e backups em `/var/lib/opensense/transactions/`. Configurações pessoais Qt são mantidas. Não execute a GUI como root.

## Driver e bateria opcionais

**Um driver já funcional deve ser mantido.** Instalar o aplicativo não o substitui. Para uma primeira instalação do driver específico, siga [drivers/README.md](../drivers/README.md): gerar um plano não instala nada. `bash install.sh --driver-only` agora é somente um atalho para esse plano.

O driver de bateria `acer-wmi-battery` é separado e não acompanha o pacote. O aplicativo usa sua interface existente, sem instalar, descarregar ou reconfigurar o módulo/serviço de bateria. O controle gráfico em tempo real usa a interface PCI do driver NVIDIA e requer uma sessão híbrida. Veja a [matriz de suporte](COMPATIBILIDADE.md).

## Remover o aplicativo

Selecione Automático em todos os canais, feche a GUI e gere o plano:

```bash
sudo bash uninstall.sh --plan
```

Revise `changes` e `preserved`. Substitua `ID_DO_PLANO` pelo campo `id` de 64 caracteres exibido:

```bash
sudo bash uninstall.sh --apply ID_DO_PLANO
```

A remoção não altera o driver nem imagens. Arquivos modificados por outra instalação são preservados. Sem manifesto, nenhuma remoção automática é feita; atualizar primeiro para 0.6.6 cria o manifesto a partir do estágio verificado. Driver é uma operação separada documentada em [recuperação](RECUPERACAO.md).

## Outros Linux

No Debian/Ubuntu, a compilação do aplicativo usa `build-essential cmake qt6-base-dev libgl1-mesa-dev python3` e Polkit da distribuição. O CI compila no Ubuntu 24.04. Isso não valida manutenção do driver ou GPU nessas distribuições. Não instale pacotes de outra distribuição nem force verificações para habilitar manutenção sem suporte.

## Erro de `noop` nos testes da candidata inicial

Use a revisão 2 do pacote. As fixtures foram corrigidas para execução por usuário comum. Não use `sudo bash install.sh`, não pule o CTest e não altere a exigência de propriedade root dos binários reais. Uma falha no CTest interrompe o script antes da cópia privilegiada do aplicativo.
