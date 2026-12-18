"""Preferências do usuário que sobrevivem a reinícios (salvas em app/storage/preferencias.json)."""
import json
import threading

from app.config import STORAGE_DIR

ARQUIVO = STORAGE_DIR / "preferencias.json"

PADRAO = {
    # Liga/desliga o acesso do C.Y.N.I.C. ao Gmail.
    "email_ativo": False,
}

_trava = threading.Lock()


def _ler():
    try:
        with ARQUIVO.open(encoding="utf-8") as f:
            dados = json.load(f)
        return {**PADRAO, **dados}
    except (FileNotFoundError, json.JSONDecodeError):
        return dict(PADRAO)


def obter(chave):
    with _trava:
        return _ler().get(chave, PADRAO.get(chave))


def definir(chave, valor):
    with _trava:
        dados = _ler()
        dados[chave] = valor
        ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
        with ARQUIVO.open("w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
    return valor


def email_ativo():
    return bool(obter("email_ativo"))


def definir_email(ativo):
    return definir("email_ativo", bool(ativo))
