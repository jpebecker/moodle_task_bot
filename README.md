<div align="center">

# 📚 MoodleBot

**Todos os prazos do Moodle da UFSC em uma tabela só, em ordem.**

![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Plataforma](https://img.shields.io/badge/plataforma-Windows-0078D6?logo=windows&logoColor=white)
![Selenium](https://img.shields.io/badge/selenium-4.6%2B-43B02A?logo=selenium&logoColor=white)
![Licença](https://img.shields.io/badge/licen%C3%A7a-Todos%20os%20direitos%20reservados-F47B20)

</div>

O MoodleBot entra em [presencial.moodle.ufsc.br](https://presencial.moodle.ufsc.br), percorre todas as disciplinas do semestre atual e reúne cada atividade com prazo, junto com o seu status de envio. Você não precisa mais abrir disciplina por disciplina para saber o que vence.

---

## ✨ Funcionalidades

| | |
|---|---|
| 🔐 **Login** | Entrada automática, inclusive em contas com mais de um vínculo (matrícula). |
| 🗂️ **Disciplinas** | Encontra sozinho todas as disciplinas do semestre atual. |
| ⏰ **Prazos** | Lê a data e a hora de `Vencimento:` de cada atividade. Mostra só o que ainda vai vencer ou inclui também o que já venceu. |
| ✅ **Status** | Abre cada atividade e lê o status de envio. |
| 🎯 **Resultado** | Tabela ao vivo, em ordem de prazo, com o que importa no topo: *“2 pendentes · a próxima vence em 4 h”*. Cada linha mostra quanto tempo falta (*em 5 h*, *há 1 dia*). |
| 📤 **Exportação** | Salva a tabela inteira em CSV UTF-8, que abre certo no Excel. |
| 📝 **Anotações** | Uma aba de anotações para cada usuário, salva no seu computador. |
| 🌗 **Visual nativo** | Segue o modo claro/escuro do Windows, usa Segoe UI Variable no Windows 11, fica nítido em qualquer escala de tela e funciona só com o teclado (Enter, Tab, Esc, Ctrl+S). |

### Legenda

Cada status tem símbolo e palavra, então a cor nunca é a única pista. Vermelho sempre quer dizer *olhe isto*.

| Status | Significado |
|---|---|
| ○ Pendente | Ainda não enviada, e o prazo não passou |
| ✓ Enviada (cinza) | Enviada, inclusive com atraso |
| ✕ Atrasada (vermelho) | Não enviada, e o prazo já passou |
| ? Sem status (vermelho) | Não foi possível ler o status; confira a atividade no Moodle |

---

## 🚀 Como começar

**Você precisa de:** Python 3.10+ e Google Chrome.

```powershell
git clone https://github.com/jpebecker/moodle_task_bot.git
cd moodle_task_bot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Não é preciso instalar driver: o Selenium Manager baixa sozinho o ChromeDriver compatível com o seu Chrome.

### Rodar os testes

```powershell
python -m unittest
```

---

## 📦 Gerar o `.exe`

```powershell
pip install pyinstaller
python build.py
```

O executável é gerado em `dist/MoodleBot.exe`. Rode o `build.py` a partir da raiz do projeto, porque o PyInstaller procura `main.py` e `assets/` a partir da pasta atual. Depois de gerar, abra o `.exe` fora da pasta do projeto para confirmar que os arquivos de `assets/` foram incluídos.

---

## ⚙️ Como funciona

```mermaid
flowchart LR
    A[Login] --> B{Mais de um<br/>vínculo?}
    B -- sim --> C[Escolhe um]
    B -- não --> D[Disciplinas do<br/>semestre atual]
    C --> D
    D --> E[Atividades com<br/>'Vencimento:']
    E --> F[Status de envio]
    F --> G[Tabela em ordem + CSV]
```

Todo o trabalho no navegador acontece em uma única sessão do Chrome em segundo plano, então a janela continua respondendo. Se algo falhar durante a busca, como uma queda de internet, o que já foi encontrado continua na tela e o Chrome é fechado. O Chrome também é fechado quando você fecha o app.

### Estrutura do projeto

```
moodle_task_bot/
├── main.py             # Ponto de entrada
├── app_interface.py    # Interface Tkinter, fluxo, credenciais, exportação CSV
├── web_functions.py    # Selenium: login, disciplinas, atividades, status, leitura de datas
├── test_moodlebot.py   # Testes: leitura de datas, status das linhas, formato dos prazos
├── build.py            # Empacotamento com PyInstaller
├── requirements.txt
└── assets/             # Ícone do app
```

---

## 🔒 Credenciais e privacidade

- Se você marcar **Lembrar meu login**, ele fica guardado no **Gerenciador de Credenciais do Windows** (via [`keyring`](https://pypi.org/project/keyring/)), protegido pela sua conta do Windows. Ele só é salvo depois que o Moodle aceita, então um erro de digitação nunca substitui um login que funciona.
- Para apagar, clique em **Esquecer login salvo** na tela de entrada, ou remova a entrada `MoodleBot` no Gerenciador de Credenciais.
- Versões antigas guardavam a senha criptografada e a chave dela em `Documentos\Moodle_Credentials`. A versão nova apaga esses arquivos ao abrir pela primeira vez, então você vai precisar digitar a senha mais uma vez.
- As anotações são arquivos de texto em `Documentos\Moodle_notes\<usuário>_notes.txt`.
- Nada é enviado para lugar nenhum além do Moodle da UFSC.

---

## ⚠️ Limitações conhecidas

- A coleta depende do HTML atual do Moodle UFSC. Se o layout do site mudar, os seletores CSS em `web_functions.py` podem precisar de ajuste.
- Só são coletadas atividades com a linha `Vencimento:` na descrição.
- Atividades que não são tarefas não têm tabela de envio, então aparecem como *Sem status*.
- O resultado é uma ajuda, não substitui conferir o Moodle você mesmo.

---

## 📄 Licença

© 2025 Becker — Todos os direitos reservados. Não é permitido usar, copiar, modificar ou distribuir este software sem autorização por escrito.
