# Recuperação e reversão · 0.6.6 beta

## Ventoinhas

Em leitura divergente ou alteração malsucedida, leia o estado de cada canal e use **Retornar ao Automático**. O aplicativo tenta todos os canais mesmo se um falhar. “Restaurado” ou “Automático confirmado” significam confirmação de valores pelo driver, não garantia da rotação física. Confira RPM e temperatura. Se aparecer **RECUPERAÇÃO NÃO CONFIRMADA**, interrompa tarefas pesadas e não continue aplicando velocidades menores.

Fechar a GUI normalmente oferece retorno ao Auto se o estado não está confirmado. Crash, suspensão e encerramento forçado não têm essa garantia. Não remova os auxiliares enquanto estiver em Manual.

## Falha de instalação do aplicativo

O build e os testes antecedem qualquer cópia. Na cópia privilegiada, os arquivos anteriores são guardados no diário da tentativa. Uma exceção capturada tenta restaurá-los e registra `failed-restored` ou `partial-recovery-required`.

O caminho do diário aparece na saída. Consulte-o como administrador; os backups são privados e os arquivos podem conter configurações locais. Não publique o conteúdo inteiro em issues. Não há comando genérico para aplicar cegamente qualquer diário. Confira o plano e os destinos antes de recuperar um arquivo.

Se os arquivos do aplicativo ficaram incoerentes, a opção usual é executar novamente **somente** `bash install.sh` a partir de uma cópia íntegra, após corrigir a falha de disco/permissão. Para voltar à aplicação anterior, instale uma cópia íntegra da versão desejada, usando explicitamente `--app-only` se o instalador antigo tiver essa opção. Não use a instalação completa antiga para desfazer uma atualização de interface.

## Falha de DKMS

O diário registra em que etapa ocorreu. Build malsucedido preserva registro prévio; um novo registro criado pela tentativa pode ser removido na reversão. Fontes em `/usr/src` podem permanecer para auditoria. Leia o log DKMS indicado pela ferramenta; o caminho comum é `/var/lib/dkms/acer-wmi-opensense/0.1.0/build/make.log`.

Para voltar ao módulo da distribuição, gere o plano em `drivers/remove-driver.sh --plan`, revise e aplique com seu ID, autorizando sincronização de imagens se exigida. O módulo em uso não é descarregado automaticamente. A remoção pode ser feita a partir de outro kernel funcional; não força build para o LTS. Se as imagens não puderem ser identificadas, a recusa é intencional: use manutenção específica da distribuição com orientação adequada.

## Falha na geração ou publicação de imagens

**Não reinicie com recuperação parcial de imagens.** Não confunda saída zero com imagem completa. Não apague hooks, hashes, locks, entradas de boot ou executáveis EFI como tentativa genérica de correção.

O OpenSense não guarda cópias completas das imagens/kernel/ESP e não promete restaurá-las automaticamente. O diário preserva configurações gerenciadas, plano e evidência das etapas; não constitui backup de boot. Na GPU, após restaurar configurações, tenta sincronizar e verificar novamente pela mesma integração. Se isso também falhar, informa recuperação parcial. Uma remoção DKMS já concluída não é anunciada como automaticamente desfeita.

Corrija a causa na integração efetivamente utilizada e gere/verifique as imagens por ela. Não escolha entre mkinitcpio e dracut só por estarem instalados. Confirme artefatos e entradas antes do próximo boot. Se o sistema já não inicializa, use o procedimento de recuperação da sua distribuição ou mídia live; não há receita universal de chroot/partição neste projeto.

## Incidente Limine relatado

A recuperação do notebook em 02/11/2026 ocorreu após atualizar um executável EFI alternativo antigo para a mesma versão do principal. Os testes descritos pelo criador sustentam a relação com esse caminho de boot, mas não demonstram o defeito interno nem causalidade do OpenSense.

Atualizar fallback EFI, alterar BootOrder ou remover hash não são funções deste programa. A versão 0.6.6 não repete essas operações. O hook `sd-btrfs-overlayfs` existente não é removido ou reescrito.
