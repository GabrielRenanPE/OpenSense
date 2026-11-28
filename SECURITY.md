# Segurança

A GUI roda como usuário. A política Polkit permite que usuários em sessão local ativa usem dois auxiliares com comandos fixos. O `opensense-fan-helper` controla ventoinhas, o perfil Acer e políticas de CPU. O `opensense-power-helper` controla a proteção da bateria e a política de suspensão PCI da NVIDIA secundária em notebooks Acer híbridos. O auxiliar administrativo legado mantém a manutenção do EnvyControl e exige autenticação. As permissões locais do power-profiles-daemon são administradas pela distribuição.

Manutenção sensível exige plano específico, ID correspondente ao estado atual, pré-condições e diário privado. Instalar o aplicativo não chama manutenção de kernel. O projeto não modifica executáveis EFI, BootOrder ou hooks para reparar inicialização. O adaptador GPU só carrega bytes root confiáveis do EnvyControl auditado; versões desconhecidas são recusadas.

Backups, confirmação de leitura e verificações de imagens reduzem riscos, mas não tornam firmware/boot infalíveis nem transformam DKMS em uma transação atômica. Falta de energia, encerramento forçado e alterações concorrentes externas podem exigir recuperação manual. Não há supervisão térmica contínua do modo Manual. Use Auto ao encerrar tarefas e não suponha recuperação depois de crash/suspensão.

## Relatar vulnerabilidades

Não publique credenciais, dados pessoais ou reprodução destrutiva em issue. Se o mantenedor habilitou Private vulnerability reporting no GitHub, use Security → Report a vulnerability. Caso contrário, solicite um canal privado pelo LinkedIn do README, sem detalhes sensíveis inicialmente. Não há suporte comercial ou prazo de resposta garantido.

A série 0.6.x é o foco de manutenção. Informe versão, operação afetada e reprodução isolada. Os testes automatizados não substituem auditoria externa, teste de firmware ou validação física. Não anuncie que o OpenSense causou ou corrigiu um Kernel Panic sem evidência.

A ausência de comandos EFI no OpenSense não basta para excluir efeitos indiretos de ferramentas do sistema. Por isso a sincronização recusa hooks externos de boot/pós-geração executáveis sem validação; não os desabilita. Os hooks de construção e presets do sistema continuam confiados, sem sandbox. Leia a matriz de compatibilidade antes de aplicar um plano sensível.
