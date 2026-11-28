# Validação controlada no notebook · pendente

Este roteiro confirma a beta no hardware depois dos testes isolados. Não simula falha de boot, não exige reinstalar drivers e não deve ser feito sob carga pesada. Até sua execução, o pacote é uma **candidata beta**, não uma versão fisicamente validada.

1. Selecione Automático, encerre o OpenSense anterior e atualize com `bash install.sh`. O driver 0.1.0 deve continuar instalado. Abra `opensense`; confira versão e configurações pessoais.
2. Observe temperatura e RPM de cada ventoinha. Confirme carga, estado, saúde e proteção da bateria já existente. Em Ajuda, “Verificar ambiente” apenas consulta e não solicita reparo de boot.
3. Sem tarefa pesada, teste Eco → Automático → Desempenho → Automático. Confira o estado real, sem interpretar o ícone como prova de rotação. Na sessão local ativa, confira as trocas de perfil sem senha nem reinício.
4. Teste Manual com uma velocidade conservadora, por exemplo 60% em temperatura baixa. Observe ambos os canais/RPM por alguns segundos e use **Retornar ao Automático**. Não force temperatura alta ou falha de escrita no notebook. Falhas intermediárias são cobertas por mocks.
5. Verifique proteção 80% com o driver que já funcionava: confirme o estado sem senha e restaure a preferência desejada. Alternar o limite não deve carregar/remover módulo de bateria ou criar serviço.
6. Passe pelas seis páginas; alterne redução de animações, redimensione, oculte/reabra e confira folha/robô/foguete/pessoa, bateria e proteção. Verifique Sobre e links.
7. Em **Modo gráfico**, alterne entre Permitir suspensão e Manter disponível. Confira a política e aguarde a leitura do estado. Com aplicativos e monitores usando a NVIDIA, ela pode continuar ativa em Eco. Teste também com a placa ociosa.
8. Em Automático, feche pelo botão da janela e confira se o processo terminou. Reabra, oculte na bandeja e use **Sair**. Registre versão do app/kernel, ações realizadas e resultado, sem publicar serial de bateria, UUID ou diagnóstico integral.

Não é necessário reinstalar/remover o driver nem regenerar imagens para validar a atualização normal. Testes reais de DKMS, atualização de kernel, boot e EnvyControl devem ocorrer em uma janela própria, com backup e caminho de recuperação já conhecidos. O ambiente de preparação não executou esses testes por você.
