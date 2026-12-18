import datetime

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

from app.config import CREDENTIALS_FILE, TOKEN_FILE
from app import preferencias

# Escopos de permissão (Leitura de E-mails e Agenda)
SCOPES = [
    'https://www.googleapis.com/auth/calendar.readonly',
    'https://www.googleapis.com/auth/gmail.readonly'
]

MSG_REAUTORIZAR = (
    "A autorização do Google venceu. Para renovar, rode no terminal: "
    "python -m app.skills.workspace_google"
)


class AutorizacaoNecessaria(Exception):
    """O token do Google não existe ou não pode mais ser renovado."""


def _salvar(creds):
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    with TOKEN_FILE.open('w', encoding='utf-8') as token:
        token.write(creds.to_json())


def autenticar_google(interativo=False):
    """Devolve credenciais válidas.

    Com interativo=False (o padrão, usado durante as conversas) nunca abre o navegador:
    se o token não existir ou não renovar, levanta AutorizacaoNecessaria.
    """
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _salvar(creds)
            return creds
        except RefreshError:
            if not interativo:
                raise AutorizacaoNecessaria(MSG_REAUTORIZAR)

    if not interativo:
        raise AutorizacaoNecessaria(MSG_REAUTORIZAR)

    flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
    creds = flow.run_local_server(port=0)
    _salvar(creds)
    return creds


def ler_agenda():
    """Puxa os próximos 5 compromissos do Google Calendar."""
    try:
        creds = autenticar_google()
        service = build('calendar', 'v3', credentials=creds)

        agora = datetime.datetime.now(datetime.timezone.utc).isoformat()
        eventos_result = service.events().list(
            calendarId='primary', timeMin=agora,
            maxResults=5, singleEvents=True,
            orderBy='startTime').execute()

        eventos = eventos_result.get('items', [])
        if not eventos:
            return "A agenda está livre. Nenhum compromisso iminente."

        resumo = "Próximos compromissos na agenda:\n"
        for evento in eventos:
            inicio = evento['start'].get('dateTime', evento['start'].get('date'))
            resumo += f"- {evento['summary']} em {inicio}\n"
        return resumo
    except AutorizacaoNecessaria as e:
        return str(e)
    except Exception as e:
        return f"Erro ao acessar a agenda: {e}"


def ler_emails():
    """Puxa os últimos 5 e-mails não lidos do Gmail (só se o acesso estiver ligado)."""
    if not preferencias.email_ativo():
        return "O acesso ao e-mail está desligado. Diga 'liga o e-mail' para liberar."
    try:
        creds = autenticar_google()
        service = build('gmail', 'v1', credentials=creds)

        resultados = service.users().messages().list(userId='me', labelIds=['INBOX', 'UNREAD'], maxResults=5).execute()
        mensagens = resultados.get('messages', [])
        if not mensagens:
            return "Caixa de entrada limpa. Nenhum e-mail não lido."

        resumo = "Últimos e-mails não lidos:\n"
        for msg in mensagens:
            msg_data = service.users().messages().get(
                userId='me', id=msg['id'], format='metadata',
                metadataHeaders=['Subject', 'From']).execute()
            headers = msg_data['payload']['headers']

            assunto = next((h['value'] for h in headers if h['name'] == 'Subject'), "Sem assunto")
            remetente = next((h['value'] for h in headers if h['name'] == 'From'), "Desconhecido")

            resumo += f"- De: {remetente} | Assunto: {assunto}\n"
        return resumo
    except AutorizacaoNecessaria as e:
        return str(e)
    except Exception as e:
        return f"Erro ao acessar os e-mails: {e}"


if __name__ == "__main__":
    # Renova a autorização do Google abrindo o navegador (rode quando o C.Y.N.I.C. avisar que venceu).
    if TOKEN_FILE.exists():
        TOKEN_FILE.unlink()
    autenticar_google(interativo=True)
    print("Google autorizado. Token salvo em", TOKEN_FILE)
