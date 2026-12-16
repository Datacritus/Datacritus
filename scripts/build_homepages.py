"""Render crawlable language-specific homepages from the shared landing template."""
import json
import re
from html import escape
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode
from build_public_context import GREEK_ORIGIN, public_url
from build_seo import chart

class LanguageHTML(HTMLParser):
    def __init__(self, other):
        super().__init__(convert_charrefs=False)
        self.other=other; self.skip=0; self.parts=[]
    def handle_starttag(self, tag, attrs):
        classes=dict(attrs).get('class','').split()
        if self.skip or any(c in classes for c in ('seo-'+self.other,'ds-copy-'+self.other)):
            if tag not in ('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'): self.skip+=1
            return
        self.parts.append(self.get_starttag_text())
    def handle_endtag(self, tag):
        if self.skip: self.skip-=1
        else: self.parts.append('</'+tag+'>')
    def handle_startendtag(self, tag, attrs):
        classes=dict(attrs).get('class','').split()
        if not self.skip and not any(c in classes for c in ('seo-'+self.other,'ds-copy-'+self.other)):
            self.parts.append(self.get_starttag_text())
    def handle_data(self, data):
        if not self.skip:self.parts.append(data)
    def handle_entityref(self, name):
        if not self.skip:self.parts.append('&'+name+';')
    def handle_charref(self, name):
        if not self.skip:self.parts.append('&#'+name+';')
    def handle_decl(self, decl):
        self.parts.append('<!'+decl+'>')
    def handle_comment(self, data):
        if not self.skip:self.parts.append('<!--'+data+'-->')

from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ORIGIN=GREEK_ORIGIN
def render_homepages(landing, comparison_metric):
    block=re.search(r"const copy=\{en:\{(.*?)\},el:\{(.*?)\}\};",landing,re.S)
    if not block:
        raise ValueError('Missing bilingual landing copy')
    for lang,part in zip(('en','el'),block.groups()):
        # Render labels and number formats in the target language, not by text replacement.
        localized_chart=chart(comparison_metric,lang)
        copy=dict(re.findall(r"(\w+):'([^']*)'",part))
        page=re.sub(r'<html lang="[^"]*">',f'<html lang="{lang}">',landing,count=1)
        page,count=re.subn(r'<svg class="chart".*?</svg>',lambda _:localized_chart,page,count=1,flags=re.S)
        if count!=1:raise ValueError('Missing homepage fallback chart')
        for key in ('label','motto','description','metrics','enter','compare','challenge','footer'):
            pattern=r'(<[^>]+id="dp-'+key+r'"[^>]*>).*?(</(?:div|h1|p|span|a)>)'
            page,n=re.subn(pattern,lambda m:m[1]+copy[key]+m[2],page,count=1,flags=re.S)
            if n!=1: raise ValueError('Missing landing element '+key)
        def translate(m):
            return m[1]+escape(copy.get(m[2],m[3]))+m[4]
        page=re.sub(r'(<(?:strong|small|span|h2)[^>]*data-tool-copy="([^"]+)"[^>]*>)(.*?)(</(?:strong|small|span|h2)>)',translate,page,flags=re.S)
        title=('Στατιστικά για την Ελλάδα και συγκρίσεις κυβερνήσεων' if lang=='el' else 'Greece Statistics &amp; Government Comparisons')+' | DATACRITUS'
        description=copy['description']
        page=re.sub(r'<title>.*?</title>','<title>'+title+'</title>',page,count=1)
        page=re.sub(r'(<meta (?:name="description"|property="og:description") content=")[^"]*',lambda m:m[1]+escape(description,quote=True),page)
        page=re.sub(r'(<meta property="og:title" content=")[^"]*',lambda m:m[1]+title,page)
        url=public_url('/'+lang+'/')
        page=page.replace('<link rel="canonical" href="'+ORIGIN+'/">','<link rel="canonical" href="'+url+'">')
        page=page.replace('property="og:url" content="'+ORIGIN+'/"','property="og:url" content="'+url+'"')
        alternates = ''.join(f'<link rel="alternate" hreflang="{code}" href="{public_url(path)}">'
                             for code,path in [('el','/el/'),('en','/en/'),('x-default','/el/')])
        image = ORIGIN + f'/assets/social/overview-{lang}.png'
        locale = 'el_GR' if lang == 'el' else 'en_GB'
        social = (f'<meta property="og:site_name" content="DATACRITUS"><meta property="og:locale" content="{locale}">'
                  f'<meta name="twitter:title" content="{title}">'
                  f'<meta name="twitter:description" content="{escape(description, quote=True)}">'
                  f'<meta name="twitter:image" content="{image}">')
        website = json.dumps({'@context':'https://schema.org', '@type':'WebSite',
                              'name':'Datacritus', 'url':url, 'inLanguage':lang}, ensure_ascii=False)
        page=page.replace('</head>',alternates+social+f'<script type="application/ld+json">{website}</script></head>')
        page=page.replace('href="dashboard.html','href="/dashboard.html').replace("'dashboard.html","'/dashboard.html").replace("fetch('data/","fetch('/data/")
        page=page.replace('/assets/social/overview-el.png',f'/assets/social/overview-{lang}.png')
        page=page.replace('href="/el/methodology/"',f'href="/{lang}/methodology/"').replace('href="/el/about/"',f'href="/{lang}/about/"')
        if lang=='en':page=page.replace('Σχετικά με το Datacritus','About Datacritus')
        page=page.replace('data-lang="en"',f'data-lang="{lang}"')
        other='en' if lang=='el' else 'el'
        switch_url = public_url('/'+other+'/')
        switch_label = 'Μετάβαση στα αγγλικά' if lang == 'el' else 'Switch language to Greek'
        page=re.sub(r'<button type="button" class="dp-lang"[^>]*>.*?</button>',
                    f'<a class="dp-lang" href="{switch_url}" lang="{other}" aria-label="{switch_label}">'+
                    ('EN' if lang=='el' else 'ΕΛ')+'</a>',page,count=1)
        page=page.replace('<body>','<body><style>html[lang="'+lang+'"] .seo-'+other+',html[lang="'+lang+'"] .ds-copy-'+other+'{display:none}</style>',1)
        parser=LanguageHTML(other)
        parser.feed(page)
        page=''.join(parser.parts)
        def dashboard_link(match):
            fragment=match[1].replace('&amp;','&')
            query=dict(parse_qsl(fragment))
            query['lang']=lang
            return 'href="/dashboard.html#'+escape(urlencode(query),quote=True)+'"'
        page=re.sub(r'href="/dashboard.html#([^"]*)"',dashboard_link,page)
        page=page.replace('class="dp-logo" href="./"',f'class="dp-logo" href="/{lang}/"')
        if lang=='el':
            labels = {
                'DATACRITUS home': 'Αρχική σελίδα Datacritus',
                'DATACRITUS tools': 'Εργαλεία Datacritus',
                'Explore Greece’s data': 'Εξερευνήστε τα δεδομένα της Ελλάδας',
                'Indicator guides': 'Οδηγοί δεικτών',
                'Project information': 'Πληροφορίες για το έργο',
                'DATACRITUS — Data Decision Democracy': 'DATACRITUS — Δεδομένα, Αποφάσεις, Δημοκρατία',
            }
            for attribute in ('aria-label', 'alt'):
                for english, greek in labels.items():
                    page = page.replace(f'{attribute}="{english}"', f'{attribute}="{greek}"')
            page=page.replace('DATACRITUS / GREECE /','DATACRITUS / ΕΛΛΑΔΑ /').replace('All indicator guides in English','Οδηγοί στα αγγλικά')
            page=page.replace('GREECE · DEMOCRACY','ΕΛΛΑΔΑ · ΔΗΜΟΚΡΑΤΙΑ').replace('ILO modelled estimate via World Bank','Μοντελοποιημένη εκτίμηση ILO μέσω Παγκόσμιας Τράπεζας')
            page=re.sub(r'(<b>)(\d+)\.(\d+)(%</b>)',r'\1\2,\3\4',page)
        challenge = "<a class=\"dp-quiz-bubble\" href=\"/el/pulse/\" style=\"display:flex;align-items:center;gap:12px;padding:14px 18px;border:2px solid #ffd166;border-radius:32px;background:#fff8e7;color:#073b4c;text-decoration:none;box-shadow:0 4px 16px #0002\"><span aria-hidden=\"true\" style=\"display:grid;place-items:center;flex-shrink:0;width:42px;height:42px;border-radius:50%;background:#ffd166;font-size:26px;font-weight:800\">?</span><span style=\"display:block;flex:1;line-height:1.3\"><strong style=\"display:block;font-size:17px\">Πόσο καλά γνωρίζεις την Ελλάδα;</strong><span style=\"display:block;font-size:13px;margin-top:3px\">Δοκίμασε το κουίζ · 10 ερωτήσεις →</span></span></a>" if lang == 'el' else "<a class=\"dp-quiz-bubble\" href=\"/en/pulse/\" style=\"display:flex;align-items:center;gap:12px;padding:14px 18px;border:2px solid #ffd166;border-radius:32px;background:#fff8e7;color:#073b4c;text-decoration:none;box-shadow:0 4px 16px #0002\"><span aria-hidden=\"true\" style=\"display:grid;place-items:center;flex-shrink:0;width:42px;height:42px;border-radius:50%;background:#ffd166;font-size:26px;font-weight:800\">?</span><span style=\"display:block;flex:1;line-height:1.3\"><strong style=\"display:block;font-size:17px\">How well do you know Greece?</strong><span style=\"display:block;font-size:13px;margin-top:3px\">Take the quiz · 10 questions →</span></span></a>"
        page=page.replace('<div class="dp-challenge" id="dp-challenge">', challenge+'<div class="dp-challenge" id="dp-challenge">', 1)
        target=ROOT/lang/'index.html'
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(page,encoding='utf-8')
        if lang=='el':
            (ROOT/'index.html').write_text(page,encoding='utf-8')
