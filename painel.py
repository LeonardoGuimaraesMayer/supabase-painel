"""Painel Supabase: uso de cada projeto comparado com o limite do plano Free.

Cada pessoa usa o próprio token (Personal Access Token do Supabase),
salvo em %APPDATA%\\supabase-painel\\config.json. Nada de token no repositório.
"""
import json
import os
import sys
import threading
import tkinter as tk
import urllib.request
from tkinter import simpledialog, messagebox

API = "https://api.supabase.com/v1"
CONFIG = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "supabase-painel", "config.json")
ATUALIZA_MS = 5 * 60 * 1000
BG, CARD = "#090a0d", "#16181f"  # mesmo tema do ClaudeTokenDeck

# Limites do plano Free (https://supabase.com/pricing)
LIMITES = {"banco": 500 * 1024**2, "storage": 1024**3, "mau": 50_000}

SQL = """select
  pg_database_size(current_database()) as banco,
  (select coalesce(sum((metadata->>'size')::bigint),0) from storage.objects) as storage,
  (select count(*) from auth.users where last_sign_in_at > now() - interval '30 days') as mau"""


def ler_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def salvar_config(cfg):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def chamar(token, metodo, caminho, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(API + caminho, data=dados, method=metodo, headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json",
        "User-Agent": "supabase-painel"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def tamanho(b):
    for un in ("B", "KB", "MB", "GB"):
        if b < 1024 or un == "GB":
            return f"{b:.0f} {un}" if un == "B" else f"{b:.1f} {un}"
        b /= 1024


def porcento(valor, limite):
    return min(100.0, 100.0 * valor / limite) if limite else 0.0


def cor(pct):
    return "#10b981" if pct < 70 else "#f59e0b" if pct < 90 else "#ef4444"


def coletar(token):
    """Lista projetos e mede o uso de cada um. Erros por projeto não derrubam o resto."""
    saida = []
    for p in chamar(token, "GET", "/projects"):
        item = {"nome": p["name"], "status": p.get("status", "?"), "erro": None}
        if p.get("status") == "ACTIVE_HEALTHY":
            try:
                item.update(chamar(token, "POST", f"/projects/{p['id']}/database/query", {"query": SQL})[0])
            except Exception as e:
                item["erro"] = str(e)[:80]
        saida.append(item)
    return saida, uso_org(token)


def uso_org(token):
    """Uso do plano inteiro (egress, funções, realtime...), igual a página Usage do site.
    shortcut: usa a API /platform (a mesma do dashboard, não documentada); se mudar, o card some."""
    linhas = []
    try:
        orgs = chamar(token, "GET", "/organizations")
    except Exception as e:
        corpo = e.read().decode(errors="ignore") if hasattr(e, "read") else ""
        dica = "token sem permissão organizations_read" if "organizations_read" in corpo else str(e)[:60]
        return [("Plano", None, None, dica)]
    for org in orgs:
        try:
            req = urllib.request.Request(
                API.replace("/v1", "/platform") + f"/organizations/{org['slug']}/usage",
                headers={"Authorization": f"Bearer {token}", "User-Agent": "supabase-painel"})
            with urllib.request.urlopen(req, timeout=30) as r:
                usos = json.loads(r.read()).get("usages", [])
        except Exception as e:
            dica = ("egress/funções/realtime: só no site (supabase.com/dashboard/org/"
                    f"{org['slug']}/usage)") if getattr(e, "code", 0) in (401, 403) else str(e)[:60]
            linhas.append((org["name"], None, None, dica))
            continue
        for u in usos:
            livre = u.get("pricing_free_units") or 0
            if livre and u.get("available_in_plan", True):
                nome = u["metric"].replace("_", " ").lower().capitalize()
                linhas.append((nome, float(u.get("usage") or 0), float(livre), org["name"]))
    return linhas


class Painel(tk.Tk):
    def __init__(self, token):
        super().__init__()
        self.token = token
        self.title("Supabase")
        self.attributes("-topmost", True)
        self.configure(bg=BG)
        self.resizable(False, False)
        self.corpo = tk.Frame(self, bg=BG, padx=10, pady=8)
        self.corpo.pack()
        self.rodape = tk.Label(self, text="carregando...", fg="#888", bg=BG, font=("Segoe UI", 8))
        self.rodape.pack(pady=(0, 6))
        self.bind("<F5>", lambda e: self.atualizar())
        self.atualizar()

    def atualizar(self):
        self.rodape.config(text="atualizando...")
        threading.Thread(target=self._buscar, daemon=True).start()
        self.after(ATUALIZA_MS, self.atualizar)

    def _buscar(self):
        try:
            (dados, org), erro = coletar(self.token), None
        except Exception as e:
            dados, org, erro = [], [], str(e)
        self.after(0, self._mostrar, dados, org, erro)

    def _mostrar(self, dados, org, erro):
        for w in self.corpo.winfo_children():
            w.destroy()
        if erro:
            tk.Label(self.corpo, text=f"Erro: {erro}\nToken inválido? Apague {CONFIG}",
                     fg="#ef4444", bg=BG, justify="left").pack()
        self.pior = 0.0
        if org:
            card = self._card("Plano Free · uso do mês")
            for nome, v, lim, extra in org:
                if v is None:
                    tk.Label(card, text=f"{nome}: {extra}", fg="#9ca3af", bg=CARD,
                             font=("Segoe UI", 8)).pack(anchor="w")
                else:
                    self._barra(card, nome[:18], porcento(v, lim), f"{v:,.2f} / {lim:,.0f}")
        for p in dados:
            card = self._card(f"{p['nome']}  ·  {p['status']}")
            if p["erro"] or "banco" not in p:
                tk.Label(card, text=p["erro"] or "pausado / sem dados", fg="#9ca3af",
                         bg=CARD, font=("Segoe UI", 8)).pack(anchor="w")
                continue
            for chave, rotulo in (("banco", "Banco"), ("storage", "Storage"), ("mau", "Usuários/mês")):
                v, lim = int(p[chave]), LIMITES[chave]
                txt = f"{v} / {lim}" if chave == "mau" else f"{tamanho(v)} / {tamanho(lim)}"
                self._barra(card, rotulo, porcento(v, lim), txt)
        import time
        alerta = "⚠ PERTO DO LIMITE FREE  ·  " if self.pior >= 80 else ""
        self.title(("⚠ " if alerta else "") + "Supabase")
        self.rodape.config(text=f"{alerta}atualizado {time.strftime('%H:%M')}  ·  F5 atualiza",
                           fg="#ef4444" if alerta else "#888")
        if alerta:
            self.bell()

    def _card(self, titulo):
        card = tk.Frame(self.corpo, bg=CARD, padx=10, pady=6, highlightthickness=1,
                        highlightbackground="#252833")
        card.pack(fill="x", pady=4)
        tk.Label(card, text=titulo, fg="#f3f4f6", bg=CARD,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        return card

    def _barra(self, card, rotulo, pct, txt):
        self.pior = max(self.pior, pct)
        linha = tk.Frame(card, bg=CARD)
        linha.pack(anchor="w", fill="x")
        tk.Label(linha, text=f"{rotulo:<13}", width=18, anchor="w", fg="#9ca3af", bg=CARD,
                 font=("Consolas", 9)).pack(side="left")
        barra = tk.Canvas(linha, width=120, height=10, bg="#252833", highlightthickness=0)
        barra.create_rectangle(0, 0, 1.2 * pct, 10, fill=cor(pct), width=0)
        barra.pack(side="left", padx=4)
        tk.Label(linha, text=f"{pct:4.0f}%  {txt}", fg="#f3f4f6", bg=CARD,
                 font=("Consolas", 9)).pack(side="left")


def main():
    cfg = ler_config()
    token = os.environ.get("SUPABASE_ACCESS_TOKEN") or cfg.get("token")
    if not token:
        raiz = tk.Tk()
        raiz.withdraw()
        token = simpledialog.askstring(
            "Supabase - token",
            "Cole seu Personal Access Token\n(supabase.com/dashboard/account/tokens):", show="*")
        raiz.destroy()
        if not token:
            sys.exit(0)
        salvar_config({"token": token.strip()})
        token = token.strip()
    Painel(token).mainloop()


if __name__ == "__main__":
    if "--teste" in sys.argv:
        assert tamanho(500 * 1024**2) == "500.0 MB"
        assert porcento(250, 500) == 50.0 and porcento(900, 500) == 100.0
        assert cor(10) == "#10b981" and cor(95) == "#ef4444"
        print("ok")
    else:
        main()
