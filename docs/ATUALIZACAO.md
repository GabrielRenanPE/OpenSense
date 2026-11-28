# Atualizar para 0.6.6 beta

## Para quem já tem ventoinhas e bateria funcionando

1. Mantenha uma cópia do código anterior e extraia o novo pacote em outra pasta.
2. Selecione **Automático**, encerre o OpenSense, inclusive na bandeja, e entre na pasta nova.
3. Execute:

```bash
bash install.sh --dry-run
bash install.sh
opensense
```

**Não execute o instalador de driver para atualizar a interface. Não é necessário reiniciar para essa atualização.** O driver DKMS 0.1.0, suas configurações preexistentes e o driver da bateria são mantidos. O instalador migra instalações antigas sem manifesto e registra backups dos arquivos do aplicativo substituídos.

As configurações pessoais (redução de animações, consultas opcionais etc.) são mantidas. A autorização de resfriamento continua específica de sessão local ativa. Não copie um auxiliar novo sobre o antigo manualmente: use o conjunto completo do pacote.

## Conferência após atualizar

Confira `Versão 0.6.6 · beta` na interface. Faça o roteiro de [validação controlada](VALIDACAO_NO_NOTEBOOK.md), começando por leituras e Auto. Não é uma rodada de investigação do boot: é uma confirmação dos controles no equipamento real, ainda necessária após os testes simulados.

O modo GPU agora abre um plano antes da aplicação. Se EnvyControl, montagem ou integração não corresponderem aos verificadores conhecidos, a troca é recusada; preserve a configuração atual e consulte a mensagem. Não use a versão antiga para contornar a recusa.

## Atualização do kernel

A instalação do aplicativo não faz manutenção de kernel. A integração DKMS existente tem `AUTOINSTALL=yes` e continua sujeita aos hooks da distribuição nas atualizações de pacotes. Confira a saída do gerenciador e o estado DKMS; possuir headers não garante compatibilidade com uma API futura.

O driver está limitado a 7.3.x e x86_64. O LTS usa o módulo da distribuição. Configurações globais antigas de `modprobe.d` são preservadas e podem continuar influenciando o LTS; esta atualização não as apaga silenciosamente. Veja [compatibilidade](COMPATIBILIDADE.md).

## Falha na atualização

Uma falha de compilação/testes ocorre antes da cópia privilegiada. Uma falha capturada de cópia tenta restaurar os arquivos anteriores e informa o diário. Se aparecer recuperação parcial, pare e siga [RECUPERACAO.md](RECUPERACAO.md). Falta de energia ou encerramento forçado não são uma transação atômica de todo o sistema; o diário ajuda a conferir o estado.

O guia de [publicação](PUBLICAR_NO_GITHUB.md) mostra como atualizar um repositório existente sem apagar seu histórico.

A sincronização de imagens e a troca de GPU também são recusadas quando há hooks executáveis externos de boot/pós-geração sem validação nesta beta. Eles são preservados. Consulte a seção de hooks em [compatibilidade](COMPATIBILIDADE.md).

## Se a primeira candidata parou nos testes de manutenção

Baixe `OpenSense-0.6.6-beta-r2.zip`, extraia a pasta `OpenSense-0.6.6-r2` e execute `bash install.sh` dentro dela, como usuário comum. Não é necessário remover build antigo, reinstalar driver ou editar arquivos de boot. O script só solicita sudo na cópia final, depois de todos os testes passarem.

A ausência opcional de WrapVulkanHeaders não impediu a compilação no log apresentado. A interrupção observada foi nas duas asserções dos testes de manutenção, corrigidas nesta revisão. Veja VALIDACAO.md para causa, reprodução e limites.
