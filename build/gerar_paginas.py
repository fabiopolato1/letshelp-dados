#!/usr/bin/env python3
"""Gera as páginas de categoria do Let's Help já com o conteúdo no HTML.

O site monta as vaquinhas no navegador (main.js), então o Google recebe uma
página vazia ("Carregando…") e com o canonical apontando para a home.
Este script pega o modelo atual do site (categoria.html) e a lista de
categorias do main.js, preenche com as causas do causes.json e grava:

  dist/categoria/<slug>.html   uma página por categoria
  dist/sitemap.xml             com data de atualização
  dist/data/causes.json        cópia de reserva usada pelo site

O main.js continua funcionando por cima: ele substitui os cards estáticos
pelos interativos assim que carrega.

Uso:
  python3 build/gerar_paginas.py                 # busca modelo e main.js no site
  python3 build/gerar_paginas.py --modelo X.html --mainjs Y.js   # arquivos locais
"""
import argparse
import html
import json
import os
import re
import shutil
import sys
import urllib.request
from datetime import date

SITE = "https://letshelp.com.br"
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEAR = "quasela"


def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "letshelp-gerador/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def ler_cats(mainjs):
    m = re.search(r"const CATS=(\{.*?\});", mainjs, re.S)
    if not m:
        sys.exit("ERRO: não achei 'const CATS=' no main.js")
    return json.loads(m.group(1))


# ---------- regras iguais às do main.js ----------
def pct(c):
    return c["raised"] / c["goal"] if c.get("goal") else 0


def is_near(c):
    return not c.get("recurring") and c.get("goal", 0) > 0 and 0.9 <= pct(c) < 1


def in_cat(c, k):
    return (c["category"] == NEAR or is_near(c)) if k == NEAR else c["category"] == k


def has_pix(c):
    return bool(c.get("pix"))


def ordenar(lista, k):
    if k == NEAR:
        return sorted(lista, key=pct, reverse=True)
    return sorted(
        lista,
        key=lambda c: (
            bool(c.get("featured")) and c["category"] == k,
            c["category"] == k,
            has_pix(c),
            c.get("supporters", 0),
        ),
        reverse=True,
    )


# ---------- HTML ----------
def e(s):
    return html.escape(str(s or ""), quote=True)


def brl(v):
    v = int(round(v or 0))
    return "R$ " + f"{v:,}".replace(",", ".")


def card(c, cats):
    meta = cats.get(c["category"], {"name": "Causa", "tone": "t-c"})
    org = ", ".join(x for x in [c.get("organizer"), c.get("location")] if x)
    p = min(100, round(pct(c) * 100)) if c.get("goal") else None
    progresso = (
        f'<p class="prog-txt">{brl(c.get("raised"))} de {brl(c.get("goal"))} ({p}% da meta)</p>'
        if p is not None
        else f'<p class="prog-txt">{brl(c.get("raised"))} arrecadados</p>'
    )
    img = (
        f'<img src="{e(c["image"])}" alt="{e(c["title"])}" loading="lazy" decoding="async" referrerpolicy="no-referrer">'
        if c.get("image")
        else ""
    )
    plataforma = e(c.get("platform") or "plataforma")
    return (
        f'<article class="cause" id="c-{e(c["id"])}">'
        f'<div class="chead {e(meta.get("tone", "t-c"))} has-img">{img}'
        f'<div class="chips-in"><a class="tag" href="/categoria/{e(c["category"])}">{e(meta["name"])}</a>'
        f'<span class="plat">{plataforma}</span></div></div>'
        f'<div class="body"><h3>{e(c["title"])}</h3>'
        f'<span class="org">{e(org)}</span>'
        f'<p class="desc">{e(c.get("description"))}</p>'
        f"{progresso}"
        f'<a class="btn btn-primary" href="{e(c["url"])}" target="_blank" rel="noopener nofollow">Doar na {plataforma}</a>'
        f"</div></article>"
    )


def json_ld(k, meta, lista):
    url = f"{SITE}/categoria/{k}"
    dados = [
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"{meta['name']}: vaquinhas verificadas",
            "description": meta["desc"],
            "url": url,
            "inLanguage": "pt-BR",
            "isPartOf": {"@type": "WebSite", "name": "Let's Help", "url": SITE + "/"},
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(lista),
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "name": c["title"], "url": c["url"]}
                    for i, c in enumerate(lista)
                ],
            },
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Início", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Categorias", "item": SITE + "/#categorias"},
                {"@type": "ListItem", "position": 3, "name": meta["name"], "item": url},
            ],
        },
    ]
    txt = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{txt}</script>\n'


def trocar(html_txt, padrao, novo, nome, flags=0):
    resultado, n = re.subn(padrao, lambda m: novo, html_txt, count=1, flags=flags)
    if n != 1:
        sys.exit(f"ERRO: o modelo mudou, não achei '{nome}'. Nada foi publicado.")
    return resultado


def pagina(modelo, k, meta, lista, atualizado):
    url = f"{SITE}/categoria/{k}"
    titulo = f"Vaquinhas de {meta['name']} verificadas | Let's Help"
    if k == NEAR:
        titulo = "Vaquinhas quase batendo a meta | Let's Help"
    desc = f"Vaquinhas verificadas de {meta['name'].lower()}. {meta['desc']}"
    t = modelo
    t = trocar(t, r"<title>.*?</title>", f"<title>{html.escape(titulo, quote=False)}</title>", "title", re.S)
    t = trocar(t, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{e(desc)}">', "description")
    t = trocar(t, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', "canonical")
    t = trocar(t, r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{e(titulo)}">', "og:title")
    t = trocar(t, r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{e(desc)}">', "og:description")
    t = trocar(t, r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', "og:url")
    if not lista:
        t = trocar(t, r"</title>", '</title>\n<meta name="robots" content="noindex,follow">', "robots")
    t = trocar(t, r"</head>", json_ld(k, meta, lista) + "</head>", "head")
    t = trocar(t, r'<section class="cat-hero" id="cat-hero">', f'<section class="cat-hero {e(meta.get("tone",""))}" id="cat-hero">', "cat-hero")
    t = trocar(t, r'<span id="crumb-cat">[^<]*</span>', f'<span id="crumb-cat">{e(meta["name"])}</span>', "crumb-cat")
    t = trocar(t, r'<h1 id="cat-title">[^<]*</h1>', f'<h1 id="cat-title">{e(meta["name"])}</h1>', "h1")
    t = trocar(t, r'<p id="cat-desc"></p>', f'<p id="cat-desc">{e(meta["desc"])}</p>', "cat-desc")
    qtd = f"{len(lista)} causa" + ("" if len(lista) == 1 else "s") + " esta semana"
    t = trocar(
        t,
        r'<div class="results-head" id="results-head" aria-live="polite"></div>',
        f'<div class="results-head" id="results-head" aria-live="polite"><h2>{qtd}</h2>'
        f"<span>Atualizado em {atualizado}</span></div>",
        "results-head",
    )
    if lista:
        cards = "".join(card(c, cats=CATS) for c in lista)
    else:
        cards = '<div class="empty"><h3>Ainda não tem causa aqui</h3><p>As causas mudam toda semana. Volte em breve ou escolha outro tema.</p></div>'
    t = trocar(
        t,
        r'<div class="causes" id="grid">(?:<div class="skel"></div>)*</div>',
        f'<div class="causes" id="grid">{cards}</div>',
        "grid",
    )
    return t


def sitemap(urls, atualizado):
    linhas = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u, prio in urls:
        linhas.append(f"  <url><loc>{u}</loc><lastmod>{atualizado}</lastmod><changefreq>weekly</changefreq><priority>{prio}</priority></url>")
    linhas.append("</urlset>")
    return "\n".join(linhas) + "\n"


def data_br(iso):
    try:
        return date.fromisoformat(iso).strftime("%d/%m/%Y")
    except ValueError:
        return iso


def main():
    global CATS
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", help="categoria.html local (padrão: baixa do site)")
    ap.add_argument("--mainjs", help="main.js local (padrão: baixa do site)")
    ap.add_argument("--saida", default=os.path.join(RAIZ, "dist"))
    a = ap.parse_args()

    modelo = open(a.modelo, encoding="utf-8").read() if a.modelo else baixar(SITE + "/categoria.html")
    if a.mainjs:
        mainjs = open(a.mainjs, encoding="utf-8").read()
    else:
        m = re.search(r'src="(/assets/js/main\.js[^"]*)"', modelo)
        if not m:
            sys.exit("ERRO: não achei o main.js no modelo")
        mainjs = baixar(SITE + m.group(1))
    CATS = ler_cats(mainjs)

    dados = json.load(open(os.path.join(RAIZ, "causes.json"), encoding="utf-8"))
    causas = dados["causes"]
    if not causas:
        sys.exit("ERRO: causes.json sem causas. Nada foi publicado.")
    atualizado_iso = dados.get("updated") or date.today().isoformat()
    atualizado = data_br(atualizado_iso)

    if os.path.isdir(a.saida):
        shutil.rmtree(a.saida)
    os.makedirs(os.path.join(a.saida, "categoria"))
    os.makedirs(os.path.join(a.saida, "data"))

    urls = [(SITE + "/", "1.0")]
    for k, meta in CATS.items():
        lista = ordenar([c for c in causas if in_cat(c, k)], k)
        with open(os.path.join(a.saida, "categoria", f"{k}.html"), "w", encoding="utf-8") as f:
            f.write(pagina(modelo, k, meta, lista, atualizado))
        if lista:
            urls.append((f"{SITE}/categoria/{k}", "0.8"))
        print(f"categoria/{k}.html  {len(lista)} causas")
    urls.append((SITE + "/apoie", "0.5"))
    urls.append((SITE + "/privacidade", "0.3"))

    with open(os.path.join(a.saida, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap(urls, atualizado_iso))
    shutil.copy(os.path.join(RAIZ, "causes.json"), os.path.join(a.saida, "data", "causes.json"))
    print(f"sitemap.xml  {len(urls)} endereços  (atualizado {atualizado_iso})")


CATS = {}
if __name__ == "__main__":
    main()
