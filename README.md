<div align="center">

# MoodleBot

**Todos os prazos do Moodle da UFSC em uma única tabela, em ordem cronológica.**

![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Plataforma](https://img.shields.io/badge/plataforma-Windows-0078D6?logo=windows&logoColor=white)
![Selenium](https://img.shields.io/badge/selenium-4.6%2B-43B02A?logo=selenium&logoColor=white)
![Licença](https://img.shields.io/badge/licen%C3%A7a-Todos%20os%20direitos%20reservados-555555)

</div>

O MoodleBot acessa o [presencial.moodle.ufsc.br](https://presencial.moodle.ufsc.br), percorre todas as disciplinas do semestre atual e reúne cada atividade com prazo, junto com o seu status de envio. Não é mais necessário abrir disciplina por disciplina para saber o que está para vencer.

## Sumário

- [Funcionalidades](#funcionalidades)
- [Instalação](#instalação)
- [Gerar o executável](#gerar-o-executável)
- [Funcionamento](#funcionamento)
- [Credenciais e privacidade](#credenciais-e-privacidade)
- [Limitações conhecidas](#limitações-conhecidas)
- [Licença](#licença)

## Funcionalidades

| Recurso | Descrição |
|---|---|
| **Login** | Acesso automático, inclusive em contas com mais de um vínculo (matrícula). |
| **Disciplinas** | Identifica automaticamente todas as disciplinas do semestre atual. |
| **Prazos** | Lê a data e a hora de `Vencimento:` de cada atividade. Exibe apenas as atividades a vencer ou inclui também as já vencidas. |
| **Status** | Abre cada atividade e lê o status de envio. |
| **Resultado** | Tabela atualizada em tempo real, ordenada por prazo, com um resumo no topo (por exemplo, *2 pendentes · a próxima vence em 4 h*). Cada linha indica o tempo restante (*em 5 h*, *há 1 dia*). |
| **Exportação** | Salva a tabela completa em CSV UTF-8, compatível com o Excel. |
| **Anotações** | Uma aba de anotações por usuário, armazenada localmente. |
| **Interface** | Acompanha o modo claro/escuro do Windows, usa Segoe UI Variable no Windows 11, mantém a nitidez em qualquer escala de tela e pode ser operada inteiramente pelo teclado (Enter, Tab, Esc, Ctrl+S). |

### Legenda de status

Cada status é identificado por um símbolo e um rótulo, de modo que a cor nunca é a única indicação. O vermelho sinaliza itens que exigem atenção.

| Status | Significado |
|---|---|
| ○ Pendente | Não enviada, com prazo em aberto |
| ✓ Enviada (cinza) | Enviada, inclusive com atraso |
| ✕ Atrasada (vermelho) | Não enviada, com prazo encerrado |
| ? Sem status (vermelho) | Não foi possível ler o status; confira a atividade no Moodle |

## Instalação

**Requisitos:** Python 3.10 ou superior e Google Chrome.

```powershell
git clone https://github.com/jpebecker/moodle_task_bot.git
cd moodle_task_bot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Não é necessário instalar o driver manualmente: o Selenium Manager baixa o ChromeDriver compatível com a versão instalada do Chrome.

### Testes

```powershell
python -m unittest
```

## Gerar o executável

```powershell
pip install pyinstaller
python build.py
```

O executável é gerado em `dist/MoodleBot.exe`. Execute o `build.py` a partir da raiz do projeto, pois o PyInstaller localiza `main.py` e `assets/` a partir do diretório atual. Após a geração, abra o `.exe` fora da pasta do projeto para confirmar que os arquivos de `assets/` foram incluídos.

## Funcionamento

```mermaid
flowchart LR
    A[Login] --> B{Mais de um<br/>vínculo?}
    B -- sim --> C[Seleção do vínculo]
    B -- não --> D[Disciplinas do<br/>semestre atual]
    C --> D
    D --> E[Atividades com<br/>'Vencimento:']
    E --> F[Status de envio]
    F --> G[Tabela ordenada + CSV]
```

Toda a navegação ocorre em uma única sessão do Chrome em segundo plano, mantendo a interface responsiva. Se ocorrer uma falha durante a busca, como uma queda de conexão, os resultados já obtidos permanecem na tela e o Chrome é encerrado. O Chrome também é encerrado ao fechar o aplicativo.

### Estrutura do projeto

```
moodle_task_bot/
├── main.py             # Ponto de entrada
├── app_interface.py    # Interface Tkinter, fluxo, credenciais, exportação CSV
├── web_functions.py    # Selenium: login, disciplinas, atividades, status, leitura de datas
├── test_moodlebot.py   # Testes: leitura de datas, status das linhas, formato dos prazos
├── build.py            # Empacotamento com PyInstaller
├── requirements.txt
└── assets/             # Ícone do aplicativo
```

## Credenciais e privacidade

- Com a opção **Lembrar meu login** marcada, as credenciais são armazenadas no **Gerenciador de Credenciais do Windows** (via [`keyring`](https://pypi.org/project/keyring/)), protegidas pela sua conta do Windows. Elas só são salvas depois que o Moodle confirma o acesso, de modo que um erro de digitação nunca substitui um login válido.
- Para removê-las, clique em **Esquecer login salvo** na tela de entrada ou exclua a entrada `MoodleBot` no Gerenciador de Credenciais.
- Versões anteriores armazenavam a senha criptografada e a respectiva chave em `Documentos\Moodle_Credentials`. A versão atual remove esses arquivos na primeira execução, sendo necessário informar a senha novamente.
- As anotações são arquivos de texto em `Documentos\Moodle_notes\<usuário>_notes.txt`.
- Nenhum dado é enviado a serviços além do Moodle da UFSC.

## Limitações conhecidas

- A coleta depende da estrutura HTML atual do Moodle UFSC. Alterações no layout do site podem exigir ajustes nos seletores CSS de `web_functions.py`.
- Apenas atividades com a linha `Vencimento:` na descrição são coletadas.
- Atividades que não são tarefas não possuem tabela de envio e, por isso, aparecem como *Sem status*.
- Os resultados servem como apoio e não substituem a conferência diretamente no Moodle.

## Licença

© 2025 Becker. Todos os direitos reservados. É proibido usar, copiar, modificar ou distribuir este software sem autorização prévia por escrito.
