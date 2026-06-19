# Sistema de Diário de Obras Digital — RDO SUAPE
> Hackathon SUAPE 2026 · Desafio DINFRA

---

## Sumário

1. [Descrição do Problema](#1-descrição-do-problema)
2. [Resultado Esperado](#2-resultado-esperado)
3. [Perfis de Usuário e Permissões](#3-perfis-de-usuário-e-permissões)
4. [Regras de Permissão por Obra](#4-regras-de-permissão-por-obra)
5. [Fluxo Operacional do RDO](#5-fluxo-operacional-do-rdo)
6. [Configuração Inteligente de Campos](#6-configuração-inteligente-de-campos)
7. [Requisitos Funcionais](#7-requisitos-funcionais)
8. [Requisitos Técnicos](#8-requisitos-técnicos)
9. [Diferenciais de Inovação](#9-diferenciais-de-inovação)
10. [Restrições e O Que Não Queremos](#10-restrições-e-o-que-não-queremos)
11. [Fluxograma Completo do Sistema](#11-fluxograma-completo-do-sistema)
12. [Sugestão de Arquitetura Técnica](#12-sugestão-de-arquitetura-técnica)

---

## 1. Descrição do Problema

Como boa prática de engenharia e em atendimento às exigências dos órgãos fiscalizadores nas esferas federal, estadual e interna corporativa, **todas as atividades executadas durante obras e serviços de engenharia devem ser devidamente registradas, auditadas e rastreadas**.

O setor de engenharia da SUAPE utiliza atualmente um aplicativo para registro do **Diário de Obra (RDO — Relatório Diário de Obra)**, porém a ferramenta apresenta limitações críticas:

| Limitação atual | Impacto |
|---|---|
| Geolocalização inadequada | Registros sem validade técnica |
| Controle de perfis externos deficiente | Risco de acesso indevido |
| Ausência de fluxo de aprovação robusto | Falta de rastreabilidade |
| Pouca flexibilidade operacional | Retrabalho e inconsistências |

---

## 2. Resultado Esperado

Disponibilizar uma **solução digital robusta, segura e flexível** que permita:

- ✅ Registro completo e estruturado das atividades diárias de obras e serviços
- ✅ Assinatura eletrônica segura dos relatórios (Gov.br / certificado digital)
- ✅ Captura confiável de fotos e vídeos com georreferenciamento automático
- ✅ Atuação eficiente de fiscais internos e externos
- ✅ Fluxo de aprovação: Fornecedor → Fiscal Externo → SUAPE
- ✅ Controle total de perfis, permissões e acessos por obra
- ✅ Emissão de relatórios individuais ou consolidados em PDF
- ✅ Operação em campo, inclusive **offline**
- ✅ Rastreabilidade integral de todas as ações

---

## 3. Perfis de Usuário e Permissões

### 3.1 Administrador do Sistema

Responsável pela governança geral da plataforma.

| Permissão | Detalhe |
|---|---|
| Cadastrar usuários | Criação de contas e perfis |
| Cadastrar obras | Registro completo de contratos |
| Criar e editar perfis | Personalização de papéis |
| Vincular usuários às obras | Designação por contrato |
| Definir permissões por obra | Controle granular |
| Reabrir RDOs aprovados | Com justificativa em log |
| Excluir RDOs | Com registro de auditoria |
| Parametrizar campos obrigatórios | Por obra/contrato |
| Gerenciar integrações | APIs, ERP, Power BI |
| Consultar auditoria completa | Acesso irrestrito aos logs |
| Emitir qualquer relatório | Individual ou consolidado |

---

### 3.2 Fiscal Externo (Empresa Contratada por SUAPE)

Empresas terceirizadas contratadas para fiscalizar determinada obra. **Acessa somente as obras para as quais for designado pelo administrador.**

| Permissão | Detalhe |
|---|---|
| Acompanhar obra vinculada | Visibilidade restrita à obra |
| Revisar relatórios do fornecedor | Análise técnica do RDO |
| Inserir pareceres técnicos | Registro de observações |
| Aprovar preliminarmente | Encaminha para SUAPE |
| Reprovar e devolver | Com solicitação de ajustes |
| Registrar conclusão da etapa | Aceite eletrônico |

---

### 3.3 Fiscal SUAPE

Responsável pela validação final, supervisão contratual e acompanhamento executivo. **Acessa somente as obras para as quais for designado.**

| Permissão | Detalhe |
|---|---|
| Revisar RDO completo | Análise técnica final |
| Aprovar ou reprovar | Decisão definitiva |
| Solicitar correções | Com comentários técnicos |
| Assinar digitalmente | Assinatura auditável |
| Bloquear edição após aprovação | Automaticamente |
| Excluir RDOs | Com registro |
| Reabrir RDOs | Apenas com justificativa |

---

### 3.4 Fornecedor / Empresa Executora

Responsável pela execução da obra ou serviço.

| Permissão | Restrição |
|---|---|
| Criar RDO | — |
| Preencher campos liberados | Apenas campos habilitados |
| Inserir fotos, vídeos e anexos | — |
| Enviar relatório para revisão | — |
| Consultar histórico | Somente leitura após aprovação |
| Corrigir RDO reprovado | Apenas se reaberto |
| ⛔ Editar após aprovação | **Bloqueado** |
| ⛔ Alterar sem reabertura | **Bloqueado** |

---

### 3.5 Consulta / Auditoria

Perfil somente leitura.

| Permissão |
|---|
| Visualização documental |
| Consulta de logs |
| Extração de relatórios autorizados |

---

## 4. Regras de Permissão por Obra

> ⚠️ **Regra central:** As permissões são concedidas **por obra/contrato**, não por perfil global.

**Exemplo prático:**
- O mesmo usuário pode ser **Fiscal** em uma obra e apenas **Consulta** em outra
- Um usuário pode visualizar apenas a obra designada pelo administrador

**O administrador poderá a qualquer tempo:**

- Adicionar ou remover usuários de obras específicas
- Definir poderes individuais por usuário
- Liberar ou restringir módulos
- Limitar edição de campos específicos
- Delegar aprovação
- Alterar permissões dinamicamente

---

## 5. Fluxo Operacional do RDO

### Visão geral do fluxo

```
FORNECEDOR → [FISCAL EXTERNO] → FISCAL SUAPE → BLOQUEIO → ASSINATURAS → FINALIZADO
```

> O Fiscal Externo é **opcional** e configurável pelo administrador por obra.

---

### Etapa 1 — Criação pelo Fornecedor

O fornecedor preenche os campos habilitados pelo Fiscal SUAPE ou administrador:

- Atividades executadas
- Equipe mobilizada
- Equipamentos utilizados
- Condições climáticas
- Comentários gerais
- **Fotos** com georreferenciamento automático
- **Vídeos** com geotag
- Ocorrências
- Anexos de documentos

> Ao concluir, seleciona: **"Enviar para revisão"**

---

### Etapa 2 — Revisão pelo Fiscal Externo *(quando existir)*

O fiscal externo poderá:

- ✅ Aprovar preliminarmente → relatório segue para SUAPE
- ❌ Reprovar → solicitar ajustes ao fornecedor
- 💬 Inserir comentários e pareceres técnicos
- 📌 Registrar conclusão da etapa (aceite eletrônico)

---

### Etapa 3 — Aprovação pelo Fiscal SUAPE

O fiscal SUAPE poderá:

- ✅ Aprovar definitivamente
- ❌ Reprovar → solicitar complementações ao fornecedor
- 💬 Inserir comentários técnicos
- 📌 Registrar conclusão da etapa

---

### Etapa 4 — Bloqueio do Documento

Após aprovação definitiva:

- RDO fica **bloqueado para edição**
- Fornecedor **perde permissão** de alteração
- Qualquer reabertura depende de Fiscal SUAPE autorizado ou Administrador

---

### Etapa 5 — Coleta de Assinaturas Eletrônicas

Somente após a aprovação definitiva e bloqueio:

- Sistema inicia a coleta de assinaturas
- Usuários habilitados assinam via **Gov.br (OAuth 2.0)** ou **certificado digital equivalente**
- Cada assinatura é registrada com: `data · hora · usuário · mecanismo de autenticação`
- Assinatura com **validade jurídica**

> ⚠️ Durante elaboração, revisão e aprovação, os participantes registram apenas o **aceite eletrônico** (conclusão da etapa) — sem assinatura jurídica.

---

### Etapa 6 — Reabertura Excepcional

Somente usuário autorizado (Admin ou Fiscal SUAPE) pode reabrir, com:

1. **Justificativa obrigatória** registrada em log de auditoria
2. **Invalidação e remoção de todas as assinaturas** já aplicadas
3. RDO retorna ao fornecedor para correções
4. Após ajustes, percorre **todo o fluxo novamente**
5. Apenas assinaturas sobre a **versão final vigente** têm validade

> Todas as ações de reabertura são registradas em trilha de auditoria.

---

### RDO Finalizado

Após coleta de todas as assinaturas obrigatórias:

- RDO considerado **formalmente finalizado**
- Disponível para **impressão** e **geração de PDF**
- Imutável permanentemente
- Auditável a qualquer momento

---

## 6. Configuração Inteligente de Campos

O sistema possui **campos padrão personalizáveis por obra**.

O fiscal ou administrador poderá:

| Ação | Descrição |
|---|---|
| Ocultar campos | Remove campos desnecessários para aquela obra |
| Tornar obrigatório | Exige preenchimento antes do envio |
| Adicionar campos extras | Campos customizados por contrato |
| Mudar ordem | Reorganiza a sequência de campos |
| Definir layout | Estrutura visual por contrato |

**Exemplos de uso:**

- **Obra civil:** exige fotos, registro de clima e ocorrências
- **Contrato de manutenção:** exige equipamentos e checklist específico

---

## 7. Requisitos Funcionais

### 7.1 Cadastro e Gestão de Contratos

- Cadastro de contratos de engenharia
- Vinculação de fiscais, gestores, fornecedores e fiscais externos
- Associação de Ordem de Serviço
- Controle de vigência
- Controle de aditivos
- Vinculação de ART/RRT
- Documentos técnicos

#### 7.1.1 Cadastro da Obra

O cadastro da obra concentra as informações estruturantes e funciona como **fonte única de informação** para todos os RDOs vinculados:

| Campo | Descrição |
|---|---|
| Número do contrato | Identificador único |
| Objeto contratual | Descrição do escopo |
| Prazos de vigência e execução | Datas de início e fim |
| Empresa contratada | Dados da executora |
| Responsável da empresa | Nome e contato |
| Fiscal SUAPE | Designação formal |
| Fiscal externo | Quando aplicável |
| Demais participantes | Organizações envolvidas |

> As informações do cadastro são automaticamente disponibilizadas nos RDOs, evitando retrabalho e divergências.

---

### 7.2 Diário de Obras Digital

- Registro diário estruturado
- Texto livre e campos estruturados
- Fotos, vídeos e anexos
- Condições climáticas
- Efetivo e equipamentos
- Ocorrências
- Paralisações
- Não conformidades
- Assinaturas digitais
- **Geração automática de PDF após a última aprovação**

---

### 7.3 Georreferenciamento e Evidência Técnica

| Requisito | Detalhe |
|---|---|
| Captura automática de coordenadas | Via GPS do dispositivo |
| Geotag em fotos e vídeos | Incorporado automaticamente |
| Data e hora automática | Sem possibilidade de alteração manual |
| Bloqueio de edição manual | Coordenadas não editáveis |
| Exibição em mapa | Integração GIS |

---

### 7.4 Assinatura e Validação

- Assinatura digital com validade jurídica (Gov.br)
- Autenticação segura (senha + MFA opcional)
- Histórico de alterações completo
- Auditoria integral de todas as ações

---

### 7.5 Relatórios e PDFs

#### PDF Individual

| Tipo | Filtro |
|---|---|
| RDO específico | Por data |
| Por período | Intervalo customizado |
| Por obra | Todos os RDOs da obra |
| Por contrato | Escopo contratual |

#### PDF Consolidado

| Tipo | Descrição |
|---|---|
| Semanal | Agrupamento por semana |
| Mensal | Agrupamento por mês |
| Por contrato | Todos os RDOs do contrato |
| Por obra | Toda a obra |
| Por empresa | Por fornecedor |
| Por período customizado | Intervalo livre |

---

### 7.6 Painéis e Indicadores

| Indicador | Tipo |
|---|---|
| Dashboard gerencial | Visão executiva |
| Obras ativas | Quantitativo em tempo real |
| Pendências de aprovação | Por etapa do fluxo |
| RDOs atrasados | Alertas de prazo |
| Indicadores físicos | Avanço de obra |
| Indicadores contratuais | Conformidade |
| SLA de aprovação | Tempo por etapa |
| Alertas automáticos | Notificações por evento |

---

## 8. Requisitos Técnicos

### 8.1 Mobilidade

| Requisito | Descrição |
|---|---|
| Android | App nativo ou híbrido |
| iOS | App nativo ou híbrido |
| Versão Web | Responsiva para navegadores |
| Operação em campo | Uso em ambientes sem internet |
| Modo offline | Registro sem conexão |
| Sincronização posterior | Upload ao recuperar conexão |
| Upload otimizado | Compressão de fotos/vídeos |

---

### 8.2 Segurança

| Requisito | Detalhe |
|---|---|
| Controle de acesso RBAC | Por perfil e por obra |
| MFA opcional | Autenticação multifator |
| Conformidade LGPD | Tratamento de dados pessoais |
| Backup automático | Redundância de dados |
| Criptografia | Em trânsito e em repouso |
| Trilha de auditoria | Log imutável de todas as ações |

---

### 8.3 Integrações

| Sistema | Tipo |
|---|---|
| Power BI | Exportação de dados para BI |
| ERP corporativo | Integração bidirecional |
| GIS / Mapas | Visualização georreferenciada |
| APIs REST | Integração com sistemas externos |

---

## 9. Diferenciais de Inovação

### 9.1 Inteligência Artificial

| Feature | Descrição |
|---|---|
| Sugestão automática de texto | IA sugere o texto do RDO baseado no histórico da obra |
| Detecção de inconsistências | Alerta sobre informações conflitantes |
| Reconhecimento visual de avanço | Análise de fotos para estimar progresso físico |
| OCR de documentos | Digitalização e extração de dados de documentos físicos |
| Transcrição de áudio | Converte voz em texto para preenchimento do RDO |

---

### 9.2 BIM / Digital Twin

| Feature | Descrição |
|---|---|
| Integração BIM | Conexão com modelo de informações da construção |
| Modelo 3D | Visualização tridimensional da obra |
| Associação RDO ao elemento | Vincula registro ao elemento construtivo no BIM |
| Comparativo planejado × executado | Dashboard de desvios físicos em 3D |

---

## 10. Restrições e O Que Não Queremos

> ❌ Soluções que apresentem qualquer dos itens abaixo **não atenderão à necessidade da SUAPE:**

| Restrição | Motivo |
|---|---|
| Sem georreferenciamento real | Invalida evidências técnicas |
| Edição sem rastreabilidade | Viola requisitos de auditoria |
| Controle inadequado de perfis externos | Risco de acesso indevido |
| Sem operação offline | Inviável em campo |
| Sem fluxo de aprovação | Sem governança do processo |
| Sem PDFs consolidados | Não atende fiscalização |
| Sem personalização por obra | Engessa o processo |
| Sem bloqueio após aprovação | Compromete a integridade |
| Sem histórico após alterações cadastrais | Perde rastreabilidade |
| Sem rastreabilidade das informações do RDO | Invalida auditoria |
| Sem cadastro único da obra | Gera inconsistências |
| Não atende governança da SUAPE | Desclassificado |

---

## 11. Fluxograma Completo do Sistema

> Cole o código abaixo no **[Mermaid Live Editor](https://mermaid.live)** para visualizar o fluxograma interativo completo.

```mermaid
flowchart TD
    classDef admin fill:#185FA5,stroke:#0C447C,color:#fff
    classDef fornecedor fill:#0F6E56,stroke:#085041,color:#fff
    classDef fext fill:#534AB7,stroke:#3C3489,color:#fff
    classDef fsuape fill:#185FA5,stroke:#042C53,color:#fff
    classDef bloqueio fill:#854F0B,stroke:#633806,color:#fff
    classDef assinatura fill:#993C1D,stroke:#712B13,color:#fff
    classDef finalizado fill:#3B6D11,stroke:#27500A,color:#fff
    classDef perigo fill:#A32D2D,stroke:#791F1F,color:#fff
    classDef decisao fill:#FAC775,stroke:#BA7517,color:#412402
    classDef modulo fill:#0F6E56,stroke:#085041,color:#fff
    classDef ia fill:#993556,stroke:#72243E,color:#fff
    classDef sistema fill:#5F5E5A,stroke:#444441,color:#fff
    classDef bim fill:#0F6E56,stroke:#04342C,color:#fff

    subgraph SETUP["⚙️ CONFIGURAÇÃO INICIAL — ADMINISTRADOR"]
        direction TB
        ADM["👤 Administrador\ncadastra a obra no sistema"]:::admin
        ADM --> CAD_OBRA["📋 Cadastro da Obra\n• Número do contrato\n• Objeto contratual\n• Prazo de vigência e execução\n• Empresa contratada e responsáveis\n• Fiscal SUAPE e Fiscal Externo\n• ART / RRT\n• Documentos técnicos"]:::admin
        CAD_OBRA --> VINCULA["🔗 Vincular Usuários por Obra\n• Define Fiscal SUAPE\n• Define Fiscal Externo\n• Define Fornecedor / Executor\n• Define perfil Consulta/Auditoria\n• Permissões individuais por obra"]:::admin
        VINCULA --> CONFIG_RDO["⚙️ Configurar Campos do RDO\n• Ocultar campos desnecessários\n• Tornar campos obrigatórios\n• Adicionar campos extras\n• Mudar ordem dos campos\n• Definir layout por contrato"]:::admin
    end

    CONFIG_RDO --> INICIO_FORN

    subgraph CRIACAO["📝 ETAPA 1 — CRIAÇÃO PELO FORNECEDOR"]
        direction TB
        INICIO_FORN["👷 Fornecedor acessa a obra vinculada\ne cria novo RDO"]:::fornecedor
        INICIO_FORN --> PREENCHE["Preenche os campos do RDO\n• Atividades executadas no dia\n• Equipe mobilizada\n• Equipamentos utilizados\n• Condições climáticas\n• Comentários gerais"]:::fornecedor
        PREENCHE --> EVIDENCIAS["📷 Insere Evidências Técnicas\n• Fotos com geotag automático GPS\n• Vídeos com geolocalização\n• Anexos e documentos\n• Data/hora capturada automaticamente\n• Bloqueio de alteração manual das coords"]:::fornecedor
        EVIDENCIAS --> OCORR["⚠️ Registra Ocorrências\n• Paralisações da obra\n• Não conformidades\n• Ocorrências gerais\n• Registro de conclusão da etapa"]:::fornecedor
        OCORR --> DEC_ENVIO{"Ação do\nFornecedor"}:::decisao
        DEC_ENVIO -->|"💾 Salvar rascunho"| PREENCHE
    end

    DEC_ENVIO -->|"📤 Enviar para revisão"| TEM_FE

    TEM_FE{"Fiscal Externo\nvinculado\nà obra?"}:::decisao
    TEM_FE -->|"Não"| FS_ACESSA
    TEM_FE -->|"Sim"| FE_ACESSA

    subgraph ETAPA2["🔍 ETAPA 2 — REVISÃO PELO FISCAL EXTERNO (OPCIONAL)"]
        direction TB
        FE_ACESSA["👔 Fiscal Externo recebe\nnotificação do sistema"]:::fext
        FE_ACESSA --> FE_REVISA["Revisa o RDO\n• Verifica atividades executadas\n• Analisa fotos, vídeos e anexos\n• Insere parecer técnico\n• Registra conclusão da etapa"]:::fext
        FE_REVISA --> DEC_FE{"Decisão\nFiscal Externo"}:::decisao
    end

    DEC_FE -->|"✅ Aprovar preliminarmente"| FS_ACESSA
    DEC_FE -->|"❌ Reprovar / Solicitar ajustes"| DEV_FE["🔄 Devolve ao Fornecedor\ncom solicitação de ajustes\nRegistrado em log de auditoria"]:::perigo
    DEV_FE --> INICIO_FORN

    subgraph ETAPA3["✅ ETAPA 3 — APROVAÇÃO PELO FISCAL SUAPE"]
        direction TB
        FS_ACESSA["🏛️ Fiscal SUAPE recebe\nnotificação do sistema"]:::fsuape
        FS_ACESSA --> FS_REVISA["Revisa o RDO\n• Análise técnica completa\n• Verifica conformidade contratual\n• Insere comentários técnicos\n• Registra conclusão da etapa"]:::fsuape
        FS_REVISA --> DEC_FS{"Decisão\nFiscal SUAPE"}:::decisao
    end

    DEC_FS -->|"✅ Aprovar definitivamente"| BLOQUEIO
    DEC_FS -->|"❌ Reprovar / Solicitar correções"| DEV_FS["🔄 Devolve ao Fornecedor\ncom solicitação de complementações\nRegistrado em log de auditoria"]:::perigo
    DEV_FS --> INICIO_FORN

    subgraph ETAPA4["🔒 ETAPA 4 — BLOQUEIO DO DOCUMENTO"]
        BLOQUEIO["Sistema bloqueia o RDO automaticamente\n• Fornecedor perde permissão de edição\n• Conteúdo consolidado e imutável\n• Versão final registrada e rastreável\n• Reabertura requer usuário autorizado"]:::bloqueio
    end

    ETAPA4 --> ETAPA5

    subgraph ETAPA5["✍️ ETAPA 5 — COLETA DE ASSINATURAS ELETRÔNICAS"]
        direction TB
        INICIA["Sistema inicia coleta\nde assinaturas eletrônicas"]:::assinatura
        INICIA --> ASSINA["Participantes habilitados assinam\n• Via Gov.br — OAuth 2.0\n• Certificado digital equivalente\n• Registrado: data · hora · usuário\n• Registrado: mecanismo de autenticação\n• Assinatura com validade jurídica"]:::assinatura
        ASSINA --> CHECK_ASSIN{"Todas as assinaturas\nobrigatórias\nforam coletadas?"}:::decisao
        CHECK_ASSIN -->|"⏳ Pendente"| ASSINA
    end

    CHECK_ASSIN -->|"✅ Sim"| FINALIZADO

    subgraph ETAPA6["🎉 RDO OFICIALMENTE FINALIZADO"]
        FINALIZADO["✅ RDO Formalizado\n• Disponível para impressão\n• Geração automática de PDF\n• Imutável permanentemente\n• Auditável a qualquer momento\n• Histórico preservado para sempre"]:::finalizado
    end

    subgraph REABER["⚠️ REABERTURA EXCEPCIONAL"]
        direction TB
        SOL_REAB["Admin ou Fiscal SUAPE\nautorizado solicita reabertura"]:::perigo
        SOL_REAB --> JUSTIF["Registra justificativa obrigatória\nem log de auditoria"]:::perigo
        JUSTIF --> INVAL["Sistema invalida e remove\ntodas as assinaturas eletrônicas\ndo documento"]:::perigo
        INVAL --> VOLTA["RDO desbloqueado\nRetorna ao Fornecedor\npara correções"]:::perigo
        VOLTA --> INICIO_FORN
    end

    ETAPA6 -.->|"Reabertura excepcional"| REABER
    ETAPA4 -.->|"Reabertura excepcional"| REABER

    subgraph RELATS["📄 MÓDULO DE RELATÓRIOS E PDFs"]
        direction LR
        PDF_IND["📑 PDF Individual\n• RDO específico\n• Por período\n• Por obra\n• Por contrato"]:::modulo
        PDF_CON["📚 PDF Consolidado\n• Semanal / mensal\n• Por contrato / obra\n• Por empresa\n• Por período customizado"]:::modulo
    end

    ETAPA6 --> RELATS

    subgraph DASH_MOD["📊 DASHBOARD E INDICADORES GERENCIAIS"]
        DASH["Painel Gerencial em Tempo Real\n• Obras ativas e em andamento\n• RDOs pendentes de aprovação\n• RDOs atrasados / em atraso\n• SLA de aprovação por etapa\n• Indicadores físicos da obra\n• Indicadores contratuais\n• Alertas automáticos"]:::modulo
    end

    RELATS --> DASH_MOD

    subgraph TECNICOS["🖥️ REQUISITOS TÉCNICOS"]
        direction LR
        MOB["📱 Mobilidade\n• Android e iOS\n• Versão Web e App\n• Modo offline em campo\n• Sincronização posterior\n• Upload otimizado"]:::sistema
        SEG["🔐 Segurança\n• Controle de acesso RBAC\n• MFA opcional\n• Conformidade LGPD\n• Backup automático\n• Criptografia de dados"]:::sistema
        INTEG["🔗 Integrações\n• Power BI\n• ERP corporativo\n• GIS / Mapas\n• APIs REST"]:::sistema
    end

    DASH_MOD --> TECNICOS

    subgraph INNOV["🤖 DIFERENCIAIS DE INOVAÇÃO"]
        direction LR
        IA_MOD["🧠 Inteligência Artificial\n• Sugestão automática de texto do RDO\n• Detecção de inconsistências\n• Reconhecimento visual de avanço físico\n• OCR de documentos físicos\n• Transcrição de áudio em texto"]:::ia
        BIM_MOD["🏗️ BIM / Digital Twin\n• Integração com modelo BIM\n• Modelo 3D navegável\n• Associação do RDO ao elemento 3D\n• Comparativo planejado × executado"]:::bim
    end

    TECNICOS --> INNOV

    subgraph AUDIT_MOD["📋 TRILHA DE AUDITORIA COMPLETA"]
        AUDIT["Todas as ações do sistema são registradas\n• Criação · edição · envio · aprovação · reprovação\n• Reabertura · invalidação de assinaturas\n• Alterações cadastrais\n• Usuário · data · hora · IP em cada ação\n• Histórico imutável e rastreável"]:::sistema
    end

    INNOV --> AUDIT_MOD

    subgraph PERFIS["👥 PERFIS E PERMISSÕES POR OBRA"]
        direction TB
        P_ADM["👤 ADMINISTRADOR\n• Cadastrar usuários e obras\n• Criar e editar perfis\n• Vincular usuários por obra\n• Definir permissões individuais\n• Reabrir e excluir RDOs\n• Parametrizar campos por contrato\n• Gerenciar integrações\n• Auditoria completa"]:::admin
        P_FE["👔 FISCAL EXTERNO\n• Acompanhar obra vinculada\n• Revisar RDOs do fornecedor\n• Inserir pareceres técnicos\n• Aprovar preliminarmente\n• Reprovar e devolver\n• Encaminhar para SUAPE"]:::fext
        P_FS["🏛️ FISCAL SUAPE\n• Revisar RDO completo\n• Aprovar ou reprovar\n• Solicitar correções\n• Inserir comentários técnicos\n• Assinar digitalmente\n• Bloquear após aprovação\n• Reabrir e excluir RDOs"]:::fsuape
        P_FORN["👷 FORNECEDOR\n• Criar e preencher RDO\n• Inserir fotos/vídeos/anexos\n• Enviar para revisão\n• Consultar histórico\n• Corrigir RDO reprovado\n• Sem edição após aprovação"]:::fornecedor
        P_CONS["👁️ CONSULTA / AUDITORIA\n• Somente leitura\n• Visualização documental\n• Consulta de logs\n• Extração de relatórios autorizados"]:::sistema
    end

    REGRA_OBRA["📌 REGRA CENTRAL: Permissões são por obra/contrato, não globais.\nO mesmo usuário pode ser Fiscal em uma obra e Consulta em outra."]:::bloqueio
    PERFIS --> REGRA_OBRA
```

---

## 12. Sugestão de Arquitetura Técnica

### Stack recomendada

| Camada | Tecnologia | Justificativa |
|---|---|---|
| Frontend Web | Next.js (React) | SSR, performance, ecosistema |
| Mobile | Expo / React Native | Código compartilhado web/mobile |
| Backend | Node.js (NestJS) ou Python (FastAPI) | REST APIs robustas |
| Banco de dados | Supabase (PostgreSQL) | RLS nativo por obra, Auth integrado |
| Armazenamento de arquivos | Supabase Storage ou S3 | Fotos, vídeos, PDFs |
| Mapas / GEO | Leaflet ou Mapbox | Visualização georreferenciada |
| Geração de PDF | Puppeteer ou pdf-lib | PDFs individuais e consolidados |
| Assinatura Digital | Gov.br OAuth 2.0 | Validade jurídica |
| Offline | IndexedDB (Dexie.js) / SQLite | Operação sem internet |
| IA | Claude API (claude-sonnet-4-6) | Sugestão de texto, OCR, transcrição |
| Dashboard BI | Power BI Embedded ou Metabase | Indicadores gerenciais |

---

### Modelo de permissões por obra

```sql
-- Tabela central de permissões granulares por obra
user_obra_roles (
  user_id     UUID,
  obra_id     UUID,
  role        ENUM('admin','fiscal_suape','fiscal_externo','fornecedor','consulta'),
  permissions JSONB,  -- permissões extras granulares
  created_at  TIMESTAMP,
  updated_at  TIMESTAMP
)
```

---

### Estados do RDO (máquina de estados)

```
RASCUNHO
  └─► ENVIADO
        └─► EM_REVISAO_FISCAL_EXT  ──► REPROVADO_EXT ──► RASCUNHO
              └─► EM_APROVACAO_SUAPE ──► REPROVADO_FS  ──► RASCUNHO
                    └─► APROVADO
                          └─► EM_ASSINATURA
                                └─► FINALIZADO
                                      └─► REABERTO ──► RASCUNHO
```

---

### Fluxo offline

```
Campo sem internet
  │
  ▼
IndexedDB / SQLite local
  │  (fila de sync)
  ▼
Reconecta internet
  │
  ▼
Upload automático em background
  │
  ▼
Servidor sincroniza e confirma
```

---

### Integração Gov.br para assinatura digital

```
Usuário clica "Assinar RDO"
  │
  ▼
Sistema redireciona para Gov.br (OAuth 2.0)
  │
  ▼
Usuário autentica (CPF + senha + MFA)
  │
  ▼
Gov.br retorna token de assinatura
  │
  ▼
Sistema gera hash do PDF final
  │
  ▼
Gov.br assina o hash com certificado
  │
  ▼
Sistema armazena: assinatura + certificado + timestamp
  │
  ▼
RDO marcado como assinado por aquele usuário
```

---

*Documento gerado para o Hackathon SUAPE 2026 — Desafio DINFRA.*
*Baseado no documento oficial: "03. Desafio 01 DINFRA - HACKATHON Suape.pdf"*
