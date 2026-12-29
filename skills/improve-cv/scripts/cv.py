#!/usr/bin/env python3
"""Read a CV, build the final version (PDF and HTML) and check the result.

  python3 cv.py read file.pdf|file.docx
  python3 cv.py build cv.json sources.json --out folder
"""
import argparse
import html
import json
import os
import re
import sys
import unicodedata
import zipfile

MAX_BYTES = 2_500_000

# Lists are compared in lowercase and without accents: English, Spanish and Portuguese.
SECTIONS = {
    "experience", "work experience", "professional experience", "education", "skills",
    "technical skills", "tech stack", "tools", "languages", "courses", "certifications",
    "courses and certifications", "projects", "volunteering", "volunteer experience",
    "publications", "awards", "achievements",
    "experiencia", "experiencia laboral", "experiencia profesional", "educacion",
    "formacion", "formacion academica", "habilidades", "habilidades tecnicas",
    "tecnologias", "herramientas", "idiomas", "cursos", "certificaciones",
    "cursos y certificaciones", "proyectos", "voluntariado", "publicaciones", "logros",
    "premios",
    "experiencia profissional", "formacao", "formacao academica", "educacao",
    "habilidades e competencias", "competencias", "certificacoes", "projetos",
    "voluntariado e projetos",
}
REMOTE = {"remoto", "remota", "remote", "remotely", "remotamente"}
RANK = re.compile(r"\b(senior|sr)\b")

CLICHES = [
    "results-driven", "results driven", "results-oriented", "passionate", "synergy",
    "synergies", "proven track record", "highly motivated", "detail-oriented",
    "team player", "fast-paced", "leveraged", "spearheaded", "self-starter",
    "apasionado", "apasionada", "orientado a resultados", "orientada a resultados",
    "orientado al logro", "orientada al logro", "sinergia", "proactivo", "proactiva",
    "amplia experiencia", "solidos conocimientos", "solida experiencia",
    "entorno dinamico", "entornos dinamicos", "trabajo bajo presion",
    "altamente motivado", "altamente motivada", "probada trayectoria",
    "pensamiento estrategico", "valor agregado", "de manera integral",
    "apaixonado", "apaixonada", "focado em resultados", "focada em resultados",
]

PERSONAL_DATA = [
    (r"\bmarital status\b|\bestado civil\b|\bsolter[oa]\b|\bcasad[oa]\b", "marital status"),
    (r"\bdate of birth\b|\bfecha de nacimiento\b|\b\d{2} (anos de edad|years old)\b|\bedad\b",
     "age"),
    (r"\b(rut|dni|curp|cedula|cpf|ssn|social security number)\b", "ID number"),
    (r"\bpretension(es)? de renta\b|\b(salary expectations|expected salary)\b",
     "salary expectations"),
    (r"\breferencias\b|\breferences (available )?(up)?on request\b", "references"),
]


def _number_words():
    es = ("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce "
          "quince dieciseis diecisiete dieciocho diecinueve veinte veintiuno veintidos "
          "veintitres veinticuatro veinticinco veintiseis veintisiete veintiocho "
          "veintinueve").split()
    en = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
          "fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()
    words = {w: i for names in (es, en) for i, w in enumerate(names)}
    for names in ("treinta cuarenta cincuenta sesenta setenta ochenta noventa cien",
                  "thirty forty fifty sixty seventy eighty ninety"):
        words.update({w: 30 + 10 * i for i, w in enumerate(names.split())})
    words.update({"doscientos": 200, "trescientos": 300, "cuatrocientos": 400,
                  "quinientos": 500, "seiscientos": 600, "setecientos": 700,
                  "ochocientos": 800, "novecientos": 900})
    return words


NUMBER_WORDS = _number_words()
_TENS = "|".join(w for w, n in NUMBER_WORDS.items() if 20 <= n < 100 and n % 10 == 0)
_UNITS = "|".join(w for w, n in NUMBER_WORDS.items() if 1 <= n <= 9)
COMPOUND = re.compile(rf"\b({_TENS})(?:\s+y\s+|[\s-]+)({_UNITS})\b", re.I)
NUMBER = re.compile(r"(\d+(?:[.,]\d+)*)(?:\s*((?i:mil|thousand)|[kK])\b"
                    r"|\s*((?i:mill[oó]n(?:es)?|milh(?:[aã]o|[oõ]es)|millions?)|MM?)\b"
                    r"|\s*((?i:hundred))\b)?")

DATE = r"(?:(?:0[1-9]|1[0-2])/)?(?:19|20)\d{2}"
DATE_RANGE = re.compile(rf"^{DATE}(?: - (?:{DATE}|Present|Actualidad|Atual))?$")


def end_and_start(dates):
    """Sort key. A year without a month counts as December, to avoid false warnings."""
    def value(d):
        if not d[-1].isdigit():
            return (9999, 0)
        return (int(d[-4:]), int(d[:2]) if "/" in d else 12)
    parts = dates.split(" - ")
    return value(parts[-1]), value(parts[0])


def no_accents(text):
    t = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in t if not unicodedata.combining(c))


def plain(text):
    """Lowercase and without accents, for comparing."""
    return no_accents(text).lower()


def key(text):
    """Letters and digits only: a quote still matches if the punctuation changed."""
    return "".join(c for c in plain(text) if c.isalnum())


def compact(text):
    """No spaces but with accents: catches letters lost when extracting."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", str(text)))


def numbers(text):
    """Numbers in one single form: "40 mil", "40k" and "40,000" are all 40000."""
    found = set()
    for n, thousand, million, hundred in NUMBER.findall(str(text)):
        parts = re.split(r"[.,]", n)
        if (thousand or million or hundred) and len(parts) == 2 and len(parts[1]) != 3:
            whole, decimals = parts
        else:
            whole, decimals = "".join(parts), ""
        zeros = 6 if million else 3 if thousand else 2 if hundred else 0
        found.add(whole + decimals.ljust(zeros, "0"))
    return found


def numbers_said(text):
    """Also numbers written as words: "forty thousand" is 40000."""
    t = no_accents(text)
    t = COMPOUND.sub(lambda m: str(NUMBER_WORDS[m[1].lower()] + NUMBER_WORDS[m[2].lower()]), t)
    t = re.sub(r"[^\W\d_]+", lambda m: str(NUMBER_WORDS.get(m[0].lower(), m[0])), t)
    alone = {"1000"} if re.search(r"\b(mil|thousand)\b", t, re.I) else set()
    if re.search(r"\bhundred\b", t, re.I):
        alone.add("100")
    return numbers(t) | alone


def pdf_reader(path):
    try:
        from pypdf import PdfReader
    except ImportError as e:
        sys.exit(f"Could not load a library ({e}). Read the PDF directly.")
    return PdfReader(path)


def missing_pdf_library():
    """The reason, if this computer cannot create and check a PDF."""
    try:
        import pypdf  # noqa: F401
        import reportlab.platypus  # noqa: F401
    except ImportError as e:
        return str(e)
    return ""


# ---------- read ----------

def read(path):
    ext = os.path.splitext(path)[1].lower()
    problems = []
    if ext == ".pdf":
        reader = pdf_reader(path)
        if reader.is_encrypted and not reader.decrypt(""):
            sys.exit("The PDF has a password. Ask for a version without it.")
        text = "\n".join(p.extract_text() or "" for p in reader.pages)
        n = len(reader.pages)
        if len(text.strip()) < 100 * n:
            problems.append("There is almost no text to extract: it is probably an image.")
        try:
            if any(len(p.images) for p in reader.pages):
                problems.append("It has images (photo, icons or logos).")
        except Exception:
            problems.append("The images could not be checked; look at the file.")
        if n > 2:
            problems.append(f"It has {n} pages.")
    elif ext == ".docx":
        with zipfile.ZipFile(path) as z:
            body = z.read("word/document.xml").decode("utf-8")
            extras = [n for n in z.namelist() if re.match(r"word/(header|footer)\d*\.xml$", n)]
            margin = "\n".join(_docx_text(z.read(n).decode("utf-8")) for n in extras).strip()
        text = (margin + "\n" + _docx_text(body)).strip()
        if "<w:tbl>" in body or "<w:tbl " in body:
            problems.append("It uses tables.")
        if "txbxContent" in body:
            problems.append("It uses text boxes.")
        if re.search(r'<w:cols[^>]*w:num="[2-9]', body):
            problems.append("It uses columns.")
        if "<pic:pic" in body:
            problems.append("It has images (photo, icons or logos).")
        if margin:
            problems.append("It has text in the header or footer, which some ATS ignore: "
                            + margin[:200])
    else:
        sys.exit("Only PDF and DOCX are supported. If it is plain text, read it directly.")

    if os.path.getsize(path) > MAX_BYTES:
        problems.append("It is larger than 2.5 MB.")
    if not re.search(r"[\w.+-]+@[\w-]+\.\w+", text):
        problems.append("No email address was found in the extracted text.")

    print("== READING PROBLEMS ==")
    print("\n".join("- " + p for p in problems) or "- None detected automatically.")
    print("(Columns in a PDF are not detected: check that the text below is in order.)")
    print("\n== TEXT AS A PROGRAM SEES IT ==")
    print(text.strip())


def _docx_text(xml):
    # Word repeats each text box in mc:Fallback for older versions.
    xml = re.sub(r"<mc:Fallback>.*?</mc:Fallback>", "", xml, flags=re.S)
    xml = re.sub(r"<w:tab/>|<w:tab [^>]*/>", " ", xml)
    xml = re.sub(r"</w:p>|<w:br[^>]*/>", "\n", xml)
    text = html.unescape(re.sub(r"<[^>]+>", "", xml))
    return re.sub(r"\n{3,}", "\n\n", text)


# ---------- check the content ----------

def sourced_lines(cv):
    if cv.get("summary"):
        yield "Summary", cv["summary"]
    for s in cv["sections"]:
        for line in s.get("lines", []):
            yield s["title"], line
        for item in s.get("items", []):
            for bullet in item.get("bullets", []):
                yield item["role"], bullet


def check(cv, sources):
    errors, warnings = [], []
    parts = [sources.get("cv", "")] + [a["answer"] for a in sources.get("answers", [])]
    keys = [key(p) for p in parts]
    everything = "\n".join(parts)

    def said(text):
        k = key(text)
        return bool(k) and any(k in f for f in keys)

    words = set(re.findall(r"\w+", plain(everything)))

    def known(text):
        """Looser, for warnings: every word appears in some source."""
        return set(re.findall(r"\w+", plain(text))) <= words

    for field in [cv["name"]] + cv["contact"]:
        if said(field) or (plain(field) in REMOTE and words & REMOTE):
            continue
        # A place can be phrased differently ("I live in Lima") or translated; exact data cannot.
        if field == cv["name"] or re.search(r"[@\d/]|\w\.\w", field):
            errors.append(f"Not in the original CV or the answers: '{field}'")
        else:
            warnings.append(f"Contact detail '{field}' is not literal. Confirm that it is true.")
    if not any("@" in c for c in cv["contact"]):
        errors.append("A contact email is missing.")
    if cv.get("headline") and not known(cv["headline"]):
        warnings.append(f"The headline '{cv['headline']}' is not literal. Confirm that it is true.")

    roles = [cv.get("headline") or ""] + [i["role"] for s in cv["sections"]
                                          for i in s.get("items", [])]
    for role in roles:
        if RANK.search(plain(role)) and not RANK.search(plain(everything)):
            errors.append(f"Raises the rank of a role without a source: '{role}'")

    formats = set()
    for s in cv["sections"]:
        if plain(s["title"]) not in SECTIONS:
            warnings.append(f"Uncommon section title: '{s['title']}'")
        if not s.get("items") and not s.get("lines"):
            errors.append(f"The section '{s['title']}' is empty.")
        order = [end_and_start(i["dates"]) for i in s.get("items", [])
                 if DATE_RANGE.match(i.get("dates") or "")]
        if order != sorted(order, reverse=True):
            warnings.append(f"'{s['title']}' does not go from most recent to oldest.")
        for item in s.get("items", []):
            if len(item.get("bullets", [])) > 5:
                warnings.append(f"'{item['role']}' has more than 5 lines. Keep the strongest.")
            if not known(item["role"]):
                warnings.append(f"The role or degree '{item['role']}' is not literal. Confirm it.")
            if item.get("organization") and not said(item["organization"]):
                errors.append(f"Organization without a source: '{item['organization']}'")
            if item.get("location") and not known(item["location"]):
                warnings.append(f"The location '{item['location']}' is not literal. Confirm it.")
            dates = item.get("dates")
            if not dates:
                warnings.append(f"'{item['role']}' has no dates.")
                continue
            if not DATE_RANGE.match(dates):
                errors.append(f"Invalid date format: '{dates}' (use MM/YYYY or YYYY)")
            formats.add("month" if "/" in dates else "year")
            for year in re.findall(r"(?:19|20)\d{2}", dates):
                if year not in everything and "/" + year[2:] not in everything:
                    errors.append(f"The year {year} of '{item['role']}' is not in the sources.")
    if len(formats) > 1:
        warnings.append("Some dates have months and others do not. "
                        "That is fine if the person does not remember them.")
    elif formats == {"year"}:
        warnings.append("The dates have no months. Ask, in case the person remembers them.")

    starts = {}
    for where, line in sourced_lines(cv):
        text, quotes = line["text"], line.get("sources") or []
        if not quotes:
            errors.append(f"[{where}] No source: '{text}'")
        for quote in quotes:
            if not said(quote):
                errors.append(f"[{where}] This quote is not in the sources: '{quote}'")
        new = numbers(text) - set().union(*[numbers_said(q) for q in quotes])
        if quotes and new:
            errors.append(f"[{where}] Number without a source ({', '.join(sorted(new))}): '{text}'")
        for cliche in CLICHES:
            if re.search(rf"\b{re.escape(cliche)}", plain(text)):
                errors.append(f"[{where}] Cliché '{cliche}': '{text}'")
        if "—" in text:
            warnings.append(f"[{where}] Em dash: '{text}'")
        if re.search(r"\b(yo|I)\b", text):
            warnings.append(f"[{where}] Uses a personal pronoun: '{text}'")
        if len(text) > 260 and where != "Summary":
            warnings.append(f"[{where}] Very long line ({len(text)} characters).")
        first = plain(text).split()[0] if text.split() else ""
        starts[first] = starts.get(first, 0) + 1
    warnings += [f"{n} lines start with '{w}'." for w, n in starts.items() if n > 2]

    visible = "\n".join(visible_texts(cv))
    if re.search(r"\[[^\]]*\]|\bXX+\b|por completar|to be completed|\bTBD\b|lorem ipsum",
                 visible, re.I):
        errors.append("There is placeholder text left.")
    for pattern, name in PERSONAL_DATA:
        if re.search(pattern, plain(visible)):
            warnings.append(f"It may include something that usually stays out: {name}.")
    return errors, warnings


# ---------- build ----------

MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "es": "Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split(),
    "pt": "Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez".split(),
}
BLUE = "#1155CC"
LINK = re.compile(r"(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?")
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")


def visible_dates(item, language):
    """03/2021 - Present  ->  Mar 2021 – Present"""
    months = MONTHS.get(language, MONTHS["en"])
    text = re.sub(r"(\d{2})/(\d{4})", lambda m: f"{months[int(m[1]) - 1]} {m[2]}",
                  item.get("dates") or "")
    return text.replace(" - ", " – ")


def blocks(cv):
    """One sequence of (kind, left, right) for the PDF, the HTML and the final check."""
    language = cv.get("language", "en")
    yield "name", cv["name"], ""
    if cv.get("headline"):
        yield "headline", cv["headline"], ""
    contact = cv["contact"]
    links = [c for c in contact if LINK.fullmatch(c)]
    if len(" • ".join(contact)) > 100 and 0 < len(links) < len(contact):
        yield "contact_1", " • ".join(c for c in contact if c not in links), ""
        contact = links
    yield "contact", " • ".join(contact), ""
    if cv.get("summary"):
        yield "summary", cv["summary"]["text"], ""
    for s in cv["sections"]:
        yield "section", s["title"], ""
        for line in s.get("lines", []):
            yield "bullet", line["text"], ""
        for item in s.get("items", []):
            dates = visible_dates(item, language)
            if item.get("organization"):
                yield "organization", item["organization"], item.get("location") or ""
                yield "role", item["role"], dates
            else:
                yield "organization", item["role"], dates
            for bullet in item.get("bullets", []):
                yield "bullet", bullet["text"], ""


def visible_texts(cv):
    return [t for _, left, right in blocks(cv) for t in (left, right) if t]


def markup(kind, text):
    """Escapes the text, adds links to the contact line and bold to 'Label: ...'."""
    safe = html.escape(text, quote=False)
    if kind.startswith("contact"):
        parts = []
        for part in text.split(" • "):
            shown = html.escape(part, quote=False)
            if re.fullmatch(r"[\w.+-]+@[\w.-]+\.\w+", part):
                target = "mailto:" + part
            elif LINK.fullmatch(part):
                target = part if part.startswith("http") else "https://" + part
            else:
                parts.append(shown)
                continue
            parts.append(f'<a href="{html.escape(target)}" color="{BLUE}"><u>{shown}</u></a>')
        return " • ".join(parts)
    if kind == "bullet":
        return re.sub(r"^([^:.]{2,30}:)(?= )", r"<b>\1</b>", safe)
    return safe


def create_html(cv, path):
    # Google Docs drops text aligned to both sides, so the right side goes after a bar.
    body, title = "font-family:Roboto", "font-family:Gabarito;font-weight:bold"
    styles = {
        "name": ("h1", f"{title};font-size:21pt;text-align:center;margin:0"),
        "headline": ("p", f"{body};font-size:10pt;text-align:center;margin:0"),
        "contact_1": ("p", f"{body};font-size:9.5pt;text-align:center;margin:0"),
        "contact": ("p", f"{body};font-size:9.5pt;text-align:center;margin:0 0 5pt 0"),
        "summary": ("p", f"{body};font-size:9.5pt;margin:0"),
        "section": ("h2", f"{title};font-size:11.5pt;margin:7pt 0 1pt 0"),
        "organization": ("h3", f"{body};font-weight:bold;font-size:9.5pt;margin:2pt 0 0 0"),
        "role": ("p", f"{body};font-size:9.5pt;margin:0"),
        "bullet": ("li", f"{body};font-size:9.5pt;margin:0"),
    }
    out, in_list = [], False
    for kind, left, right in blocks(cv):
        if (kind == "bullet") != in_list:
            in_list = not in_list
            out.append("<ul>" if in_list else "</ul>")
        tag, css = styles[kind]
        inside = markup(kind, left) + (" | " + html.escape(right, quote=False) if right else "")
        out.append(f'<{tag} style="{css};color:#000000">{inside}</{tag}>')
    if in_list:
        out.append("</ul>")
    language = html.escape(cv.get("language", "en"))
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<!doctype html><html lang="{language}"><head><meta charset="utf-8">'
                f"<title>CV - {html.escape(cv['name'])}</title>"
                "<style>@page{margin:11mm}</style></head><body>\n"
                + "\n".join(out) + "\n</body></html>\n")


def load_fonts(texts):
    """Fonts shipped with the skill: once embedded, the text extracts the same everywhere."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    for name, file in [("CV", "Roboto-Regular"), ("CV-Bold", "Roboto-Bold"),
                       ("Title", "Gabarito-Bold"), ("Name", "Gabarito-ExtraBold")]:
        pdfmetrics.registerFont(TTFont(name, os.path.join(FONTS, file + ".ttf")))
    pdfmetrics.registerFontFamily("CV", normal="CV", bold="CV-Bold",
                                  italic="CV", boldItalic="CV-Bold")

    def missing(font, text):
        glyphs = pdfmetrics.getFont(font).face.charToGlyph
        return {c for c in text if ord(c) not in glyphs and not c.isspace()}

    everything = "".join(texts)
    if missing("CV", everything):
        sys.exit("ERROR: the font does not support these characters: "
                 + " ".join(sorted(missing("CV", everything))))
    return ("CV-Bold", "CV-Bold") if missing("Title", everything) else ("Name", "Title")


def create_pdf(cv, path):
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.pagesizes import A4, LETTER
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate
    name_font, title_font = load_fonts(visible_texts(cv))

    class TwoSides(Flowable):
        """Text on the left and date or place on the right. Not a table, because of ATS."""

        def __init__(self, left, right, style):
            super().__init__()
            self.left = Paragraph(html.escape(left, quote=False), style)
            self.right = Paragraph(html.escape(right, quote=False),
                                   ParagraphStyle("right", parent=style, fontName="CV",
                                                  alignment=TA_RIGHT))
            self.right_width = stringWidth(right, "CV", style.fontSize) + 2
            self.keepWithNext = 1
            self.spaceBefore, self.spaceAfter = style.spaceBefore, style.spaceAfter

        def wrap(self, width, height):
            self.full_width = width
            self.left_height = self.left.wrap(width - self.right_width - 10, height)[1]
            self.right_height = self.right.wrap(self.right_width, height)[1]
            return width, self.left_height

        def draw(self):
            self.left.drawOn(self.canv, 0, 0)
            self.right.drawOn(self.canv, self.full_width - self.right_width,
                              self.left_height - self.right_height)

    def attempt(k):
        def style(name, size, font="CV", before=0, after=0, **extra):
            return ParagraphStyle(name, fontName=font, fontSize=size * k,
                                  leading=size * k * 1.22, spaceBefore=before * k,
                                  spaceAfter=after * k, **extra)

        styles = {
            "name": style("name", 21, name_font, alignment=TA_CENTER),
            "headline": style("headline", 10, alignment=TA_CENTER, after=1),
            "contact_1": style("contact_1", 9.5, alignment=TA_CENTER),
            "contact": style("contact", 9.5, alignment=TA_CENTER, after=6),
            "summary": style("summary", 9.5),
            "section": style("section", 11.5, title_font, before=8, after=2, keepWithNext=1),
            "organization": style("organization", 9.5, "CV-Bold", before=3, keepWithNext=1),
            "role": style("role", 9.5, keepWithNext=1),
            "bullet": style("bullet", 9.5, leftIndent=30, bulletIndent=17,
                            bulletFontName="CV", bulletFontSize=9.5 * k),
        }
        story = [TwoSides(left, right, styles[kind]) if right else
                 Paragraph(markup(kind, left), styles[kind],
                           bulletText="•" if kind == "bullet" else None)
                 for kind, left, right in blocks(cv)]
        doc = SimpleDocTemplate(
            path, pagesize=LETTER if cv.get("paper") == "letter" else A4,
            leftMargin=30, rightMargin=30, topMargin=32, bottomMargin=30,
            title=f"CV - {cv['name']}", author=cv["name"], lang=cv.get("language", "en"))
        doc.build(story)
        return doc.page

    # A bit larger if there is room, a bit smaller if that makes it fit on one page.
    for k in (1.1, 1.05, 1.0, 0.96):
        if attempt(k) == 1:
            return
    attempt(1.05)


def check_pdf(cv, path):
    """Extracts the text of the final file and looks for every block, in order."""
    errors, warnings = [], []
    reader = pdf_reader(path)
    raw = "".join(p.extract_text() or "" for p in reader.pages)
    extracted = compact(raw)
    if any(unicodedata.category(c) in ("Cc", "Co") and c not in "\n\r\t" for c in raw):
        errors.append("The PDF has unreadable characters in its extracted text.")
    pos = 0
    for text in visible_texts(cv):
        wanted = compact(text)
        i = extracted.find(wanted, pos)
        if i < 0:
            reason = "out of order" if wanted in extracted else "lost or changed"
            errors.append(f"Text {reason} in the PDF: '{text}'")
        else:
            pos = i + len(wanted)
    if any(len(p.images) for p in reader.pages):
        errors.append("The PDF contains images.")
    if os.path.getsize(path) > MAX_BYTES:
        errors.append("The PDF is larger than 2.5 MB.")
    if len(reader.pages) > 1:
        warnings.append(f"It has {len(reader.pages)} pages. With less than 10 years of "
                        "experience, one is better.")
    return errors, warnings, len(reader.pages)


def report(errors, warnings):
    for e in errors:
        print("ERROR: " + e)
    for w in warnings:
        print("WARNING: " + w)


def build(cv_path, sources_path, out):
    with open(cv_path, encoding="utf-8") as f:
        cv = json.load(f)
    with open(sources_path, encoding="utf-8") as f:
        sources = json.load(f)
    try:
        errors, warnings = check(cv, sources)
    except (KeyError, TypeError) as e:
        sys.exit(f"ERROR: a field is missing or has another format: {e}. "
                 "See references/format.md")
    report(errors, warnings)
    if errors:
        sys.exit(f"\nNOT CREATED: {len(errors)} content error(s).")

    os.makedirs(out, exist_ok=True)
    pdf = os.path.join(out, "CV - " + re.sub(r'[\\/:*?"<>|]', "", cv["name"]) + ".pdf")
    page = os.path.join(out, "cv.html")
    missing = missing_pdf_library()
    if missing:
        create_html(cv, page)
        print("\nOK: every quote exists and no number is new.")
        print(f"NO PDF: could not load a library ({missing}).")
        print(f"HTML for Google Docs: {page}")
        return
    create_pdf(cv, pdf)
    errors, warnings, pages = check_pdf(cv, pdf)
    report(errors, warnings)
    if errors:
        os.remove(pdf)
        sys.exit(f"\nDO NOT DELIVER: {len(errors)} error(s) reading the generated PDF.")
    create_html(cv, page)
    print("\nOK: every quote exists and no number is new.")
    print(f"OK: the text of the PDF extracts complete and in order "
          f"({pages} page(s), {os.path.getsize(pdf) // 1024} KB, no images).")
    print(f"PDF: {pdf}\nHTML for Google Docs: {page}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="action", required=True)
    a = sub.add_parser("read")
    a.add_argument("file")
    b = sub.add_parser("build")
    b.add_argument("cv")
    b.add_argument("sources")
    b.add_argument("--out", default=".")
    args = p.parse_args()
    if args.action == "read":
        read(args.file)
    else:
        build(args.cv, args.sources, args.out)
