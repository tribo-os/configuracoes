# Configurações

contas, sessões, energia e dispositivos do Tribo OS.

Componente integrado à distribuição. Requer os serviços do sistema e não deve ser carregado como app de terceiros.

## Integração com o Tribo OS

O manifesto `tribo.json` define a identidade permanente, as dependências, as permissões declaradas e a entrada. Preserve o UUID ao atualizar ou renomear o projeto.

Serviços fornecidos — system.settings

Dependências — runtime do Tribo OS

## Licença

O código próprio segue a licença BSD-2-Clause. As bibliotecas e fontes de terceiros mantêm suas licenças. A licença do código não se estende às marcas e ilustrações.

## Painel 0.2.3

A Loja distribui a interface. O serviço de sistema instala separadamente o pacote Python painel no diretório do FastAPI principal. A API exige uma sessão do desktop. Consulte os modelos em /docs. No FreeBSD os dados por conta ficam em /var/db/tribo-panel/settings.sqlite3. O serviço privilegiado chama operações específicas. Não há terminal genérico nem necessidade de conceder sudo ao navegador.

### Requisitos e cobertura

- Contas, inicialização e bloqueio usam o cadastro local, a política do computador e as preferências por usuário. Alterações administrativas exigem sessão local.
- Região, relógio, ortografia e informações do sistema usam o sistema local e o Hunspell.
- Energia, dispositivos e serviços de rede mostram o inventário disponível. Alterações de hardware dependem dos respectivos serviços.
- Segurança registra auditoria, regras em rascunho e verificações locais. O PF admite testes por 60 segundos e confirmação administrativa. O ClamAV é instalado sob demanda pelo painel.
- Permissões restringem o provedor de API do aplicativo e a política de mídia de novos quadros. Isso não isola processos nativos.
- O cofre permite gerar chaves e certificados. Vínculos SSH não alteram authorized_keys. Não há alteração da confiança do navegador. DarkNode depende do serviço externo.
- Backup local manual com restauração em nova pasta. Agendamento e destinos remotos pendentes.

### Operações

| Seção | Método | Rota | Finalidade |
|---|---|---|---|
| Privacidade e histórico | GET | /api/settings/panel/privacy | Consultar preferências de privacidade e acessibilidade |
| Privacidade e histórico | PUT | /api/settings/panel/privacy | Atualizar opções do desktop para a conta ativa |
| Permissões de aplicativos | GET | /api/settings/panel/permissions | Consultar permissões declaradas e controles do Tribo |
| Permissões de aplicativos | PUT | /api/settings/panel/permissions/{ident} | Restringir ou restabelecer acesso já disponível no aplicativo |
| Dispositivos | GET | /api/settings/panel/devices/{section} | Identificar dispositivos a partir do inventário do FreeBSD |
| Atualizações | GET | /api/settings/panel/updates | Comparar a versão da base e os commits instalados com o catálogo local |
| Região, idioma e hora | GET | /api/settings/panel/locale/preferences | Consultar formatos da conta e horário do servidor |
| Região, idioma e hora | PUT | /api/settings/panel/locale/preferences | Salvar idioma, formato regional e exibição do relógio |
| Região, idioma e hora | POST | /api/settings/panel/locale/manual-clock | Ajustar relógio local com NTP desligado (administrador) |
| Sobre este sistema | GET | /api/settings/panel/locale/system | Consultar hardware e volume raiz |
| Ortografia | GET | /api/settings/panel/locale/spell | Listar dicionários e preferências desta conta |
| Ortografia | PUT | /api/settings/panel/locale/spell | Salvar dicionário pessoal e integração com editores |
| Ortografia | PUT | /api/settings/panel/locale/spell/{code} | Instalar dicionário verificado ou desativá-lo nesta conta |
| Ortografia | POST | /api/settings/panel/locale/check | Consultar uma palavra localmente com Hunspell |
| Contas e inicialização | GET | /api/settings/panel/profiles/accounts | Consultar perfis locais do FreeBSD |
| Contas e inicialização | PUT | /api/settings/panel/profiles/role | Alterar grupo administrativo mediante confirmação local |
| Contas e inicialização | GET | /api/settings/panel/profiles/startup | Listar aplicativos instalados e início automático desta conta |
| Contas e inicialização | PUT | /api/settings/panel/profiles/startup | Escolher aplicativos e atrasos de zero a 600 segundos |
| Contas e inicialização | POST | /api/settings/panel/profiles/startup/claim | Obter uma única vez os aplicativos desta sessão gráfica |
| Segurança · Firewall e proteção | GET | /api/settings/panel/security/status | Consultar estado local do PF, ClamAV e portas de serviços |
| Segurança · Firewall e proteção | GET | /api/settings/panel/security/firewall | Consultar o catálogo e regras em rascunho |
| Segurança · Firewall e proteção | POST | /api/settings/panel/security/firewall/services | Cadastrar serviço sem iniciar processos |
| Segurança · Firewall e proteção | POST | /api/settings/panel/security/firewall/rules | Preparar regra de entrada ou saída |
| Segurança · Firewall e proteção | PUT | /api/settings/panel/security/firewall/rules/{key} | Editar uma regra em rascunho |
| Segurança · Firewall e proteção | DELETE | /api/settings/panel/security/firewall/rules/{key} | Remover uma regra em rascunho |
| Segurança · Firewall e proteção | GET | /api/settings/panel/security/events | Consultar auditoria da conta |
| Segurança · Firewall e proteção | POST | /api/settings/panel/security/integrity/{kind} | Verificar pacotes, avisos locais, discos ou memória |
| Segurança · Firewall e proteção | POST | /api/settings/panel/security/scan | Verificar pasta do Workspace com ClamAV sem modificar arquivos |
| Segurança · Firewall e proteção | GET | /api/settings/panel/security/reports | Ler o último resultado de cada verificação |
| Bloqueio de tela | GET | /api/settings/panel/lock/appearance | Ler aparência da tela de bloqueio da conta |
| Bloqueio de tela | PUT | /api/settings/panel/lock/appearance | Salvar aparência sem alterar o tempo de bloqueio |
| Chaves e credenciais | GET | /api/settings/panel/keys | Listar identidades da conta sem expor chaves privadas |
| Chaves e credenciais | POST | /api/settings/panel/keys/ssh | Criar identidade SSH cifrada com frase secreta |
| Chaves e credenciais | POST | /api/settings/panel/keys/profiles | Associar uma identidade SSH a um destino sem abrir conexão |
| Chaves e credenciais | DELETE | /api/settings/panel/keys/{kind}/{ident} | Remover perfil de saída ou cópia importada do cofre |
| Chaves e credenciais | POST | /api/settings/panel/keys/authorities | Criar autoridade X.509 raiz ou subordinada privada |
| Chaves e credenciais | POST | /api/settings/panel/keys/certificates | Emitir certificado X.509 com nova chave no cofre |
| Chaves e credenciais | GET | /api/settings/panel/keys/pfx | Listar arquivos pessoais PKCS#12 no Workspace, até 8 MiB |
| Chaves e credenciais | POST | /api/settings/panel/keys/pfx | Importar PKCS#12 para o cofre pessoal com nova senha |
| Chaves e credenciais | GET | /api/settings/panel/keys/site | Consultar o certificado público desta instalação do Tribo |
| Backups e restauração | GET | /api/settings/panel/backup | Consultar plano e histórico de cópias desta conta |
| Backups e restauração | POST | /api/settings/panel/backup | Criar cópia local manual em Workspace/Backups |
| Backups e restauração | PUT | /api/settings/panel/backup/plan | Escolher pastas e proteção da próxima cópia manual |
| Backups e restauração | POST | /api/settings/panel/backup/{name}/verify | Validar SHA-256 da cópia local |
| Backups e restauração | POST | /api/settings/panel/backup/{name}/restore | Restaurar pastas selecionadas em nova pasta do Workspace |
| Configurações | GET | /api/settings/panel/status | Conferir disponibilidade dos módulos e armazenamento |
| Firewall PF | GET | /api/settings/panel/security/firewall/live | Consultar o teste e o vencimento |
| Firewall PF | POST | /api/settings/panel/security/firewall/apply | Testar uma versão do rascunho |
| Firewall PF | POST | /api/settings/panel/security/firewall/confirm | Confirmar com token e persistir no boot |
| Firewall PF | POST | /api/settings/panel/security/firewall/rollback | Cancelar com token |

### Firewall 0.2.2

Requer o serviço do sistema 0.2.2 no FreeBSD. A política do computador é substituída pelo rascunho da conta administradora. O primeiro acerto vence. As regras usam porta de destino, origem para entrada e destino para saída. Acesso administrativo, loopback e tráfego sem regra permanecem permitidos. Não há limpeza global de estados. Teste com novas conexões.

Um processo independente da API verifica o socket do sshd em escuta na rede e a resposta HTTPS local durante 60 segundos. A perda da rota externa impede a confirmação remota e o prazo restaura a política anterior. Verifique ambas as conexões de fora antes de confirmar. Após a confirmação a política permanece ativa. A configuração usa /etc/tribo-pf.conf e /etc/rc.conf.d/pf. Políticas externas não são substituídas.

### ClamAV 0.2.3

O serviço principal instala o pacote do FreeBSD sob solicitação de administrador. O FreshClam atualiza as bases com a conta clamav. A verificação roda com a identidade do usuário, sob demanda, sem seguir links. A barra conta etapas concluídas. O SQLite mantém as últimas 240 linhas do trabalho por conta e o relatório da última varredura, com até 200 detecções listadas. Fechar o painel mantém a tarefa em andamento. Reiniciar o serviço interrompe a tarefa.

| Método | Rota | Finalidade |
|---|---|---|
| POST | /api/settings/panel/security/clamav/jobs | Iniciar install, update ou scan com caminho relativo ao Workspace |
| GET | /api/settings/panel/security/clamav/status | Consultar operação, log e bases |
| GET | /api/settings/panel/security/clamav/quarantine | Listar quarentena |
| POST | /api/settings/panel/security/clamav/quarantine | Isolar um arquivo por scan_id e index |
| POST | /api/settings/panel/security/clamav/quarantine/{key}/restore | Restaurar no local original sem sobrescrever |

A quarentena guarda arquivos da conta em /home/USUARIO/.tribo-quarantine, fora do Workspace, e exige que origem e destino estejam no mesmo sistema de arquivos. A integração do Saci 0.1.17 requer a ponte do desktop atualizada.

Na versão 0.2.7, scan aceita o valor reservado @workspace para verificar a raiz da conta e suas subpastas, inclusive pastas criadas pelo usuário. Os volumes ZFS das pastas padrão são enviados explicitamente ao ClamAV. A verificação ignora links simbólicos e outras montagens.
