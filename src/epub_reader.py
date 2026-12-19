"""Extract local text from small, reflowable EPUBs without rendering markup."""
from html.parser import HTMLParser
from io import BytesIO
import posixpath
import re
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

MAX_ENTRY = 8 * 1024 * 1024
MAX_TOTAL = 160 * 1024 * 1024
MAX_ARCHIVE = 35 * 1024 * 1024
INVALID = "El EPUB está dañado o su estructura no es compatible."
LIMIT = "El EPUB supera los límites de tamaño de esta versión."

def local(tag):
    return tag.rsplit("}", 1)[-1]

def path_for(base, href):
    uri = urlsplit(href)
    path = unquote(uri.path)
    if uri.scheme or uri.netloc or not path or path.startswith("/") or "\\" in path or "\x00" in path:
        raise ValueError(INVALID)
    result = posixpath.normpath(posixpath.join(base, path))
    if result == ".." or result.startswith("../"):
        raise ValueError(INVALID)
    return result

def xml(data):
    # Strip NUL only for the check so UTF-16/32 declarations cannot hide DTDs.
    # EPUB control XML requires no custom entities. ElementTree never fetches URLs.
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b", data.replace(b"\x00", b""), re.I):
        raise ValueError(INVALID)
    return ET.fromstring(data)

class XHTML(HTMLParser):
    blocks = set("address article aside blockquote br dd div dl dt figcaption figure footer h1 h2 h3 h4 h5 h6 header hr li main ol p pre section table td th tr ul".split())
    hidden = {"head", "script", "style", "svg", "math", "noscript", "template"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.anchors = {}
        self.ignored = []
        self.saw_body = False

    def handle_starttag(self, tag, attrs):
        if tag == "body" and not self.ignored:
            self.parts.clear()
            self.anchors.clear()
            self.saw_body = True
        if tag in self.hidden:
            self.ignored.append(tag)
        if not self.ignored:
            for key, value in attrs:
                if key in ('id', 'xml:id', 'name') and value:
                    self.anchors.setdefault(value, len(self.parts))
        if not self.ignored and tag in self.blocks:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.ignored:
            if self.ignored[-1] == tag:
                self.ignored.pop()
            return
        if tag in self.blocks:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(re.sub(r"\s+", " ", data))

    def text(self):
        return "\n\n".join(line.strip() for line in "".join(self.parts).splitlines() if line.strip())

def decode_chapter(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    return data.decode("utf-8-sig")

def authored_toc(opf, items, spine, read):
    nav = next((x for x in items.values() if "nav" in x.get("properties", "").split()), None)
    ncx = items.get(spine.get("toc"))
    for source in (nav, ncx):
        if source is None:
            continue
        try:
            name = path_for(posixpath.dirname(opf), source.attrib["href"])
            data = read(name)
            if source is nav:
                data = re.sub(rb"<!DOCTYPE\s+html\s*>", b"", data, count=1, flags=re.I)
            doc = xml(data)
            if source is nav:
                toc = next(x for x in doc.iter() if local(x.tag) == "nav"
                           and "toc" in x.get("{http://www.idpf.org/2007/ops}type", "").split())
                links = [(x.get("href"), "".join(x.itertext()))
                         for x in toc.iter() if local(x.tag) == "a"]
            else:
                toc = next(x for x in doc.iter() if local(x.tag) == "navMap")
                links = []
                for node in toc.iter():
                    if local(node.tag) != "navPoint":
                        continue
                    ref = next((x for x in node if local(x.tag) == "content"), None)
                    label = next((x for x in node if local(x.tag) == "navLabel"), None)
                    if ref is not None and label is not None:
                        links.append((ref.get("src"), "".join(label.itertext())))
        except (ValueError, KeyError, ET.ParseError, StopIteration):
            continue
        result = []
        for href, title in links:
            title = " ".join(title.split())
            if not href or not title:
                continue
            try:
                uri = urlsplit(href)
                target = path_for(posixpath.dirname(name), href) if uri.path else name
                if uri.scheme or uri.netloc:
                    continue
                result.append((target, unquote(uri.fragment), title))
            except ValueError:
                continue
        if result:
            return result
    return []


def extract_epub(data, *, with_toc=False):
    if len(data) > MAX_ARCHIVE:
        raise ValueError(LIMIT)
    try:
        with ZipFile(BytesIO(data)) as z:
            entries = z.infolist()
            names = set(z.namelist())
            if len(names) != len(entries):
                raise ValueError(INVALID)
            if len(entries) > 4000 or sum(x.file_size for x in entries) > MAX_TOTAL:
                raise ValueError(LIMIT)
            def read(name):
                info = z.getinfo(name)
                if info.flag_bits & 1:
                    raise ValueError("No se admiten EPUB protegidos con DRM.")
                if info.file_size > MAX_ENTRY:
                    raise ValueError(LIMIT)
                with z.open(info) as f:
                    content = f.read(MAX_ENTRY + 1)
                if len(content) > MAX_ENTRY:
                    raise ValueError(LIMIT)
                return content
            if read("mimetype").strip() != b"application/epub+zip":
                raise ValueError(INVALID)
            if "META-INF/encryption.xml" in names:
                algorithms = [x.get("Algorithm") for x in xml(read("META-INF/encryption.xml")).iter()
                              if local(x.tag) == "EncryptionMethod"]
                font_obfuscation = {"http://www.idpf.org/2008/embedding", "http://ns.adobe.com/pdf/enc#RC"}
                if not algorithms or any(x not in font_obfuscation for x in algorithms):
                    raise ValueError("No se admiten EPUB protegidos con DRM.")
            roots = xml(read("META-INF/container.xml"))
            rootfile = next(x for x in roots.iter() if local(x.tag) == "rootfile")
            opf = path_for("", rootfile.attrib["full-path"])
            package = xml(read(opf))
            meta = next(x for x in package if local(x.tag) == "metadata")
            if any(x.get("property") == "rendition:layout" and (x.text or "").strip() == "pre-paginated" for x in meta):
                raise ValueError("Este EPUB tiene diseño fijo. Usa un EPUB de texto ajustable.")
            title = next((" ".join("".join(x.itertext()).split()) for x in meta
                          if local(x.tag) == "title" and "".join(x.itertext()).strip()), "")
            manifest = next(x for x in package if local(x.tag) == "manifest")
            items = {x.get("id"): x for x in manifest if local(x.tag) == "item"}
            spine = next(x for x in package if local(x.tag) == "spine")
            chapters = []
            offsets = {}
            offset = 0
            toc = authored_toc(opf, items, spine, read) if with_toc else []
            targets = {}
            for path, fragment, _ in toc:
                targets.setdefault(path, set()).add(fragment)
            budget = MAX_TOTAL
            text_budget = 12 * 1024 * 1024
            for ref in spine:
                if local(ref.tag) != "itemref" or ref.get("linear") == "no":
                    continue
                if "rendition:layout-pre-paginated" in ref.get("properties", "").split():
                    raise ValueError("Este EPUB tiene diseño fijo. Usa un EPUB de texto ajustable.")
                item = items[ref.attrib["idref"]]
                if item.get("media-type") not in {"application/xhtml+xml", "text/html"}:
                    continue
                name = path_for(posixpath.dirname(opf), item.attrib["href"])
                budget -= z.getinfo(name).file_size
                if budget < 0:
                    raise ValueError(LIMIT)
                parser = XHTML()
                parser.feed(decode_chapter(read(name)))
                parser.close()
                plain = parser.text()
                if plain:
                    text_budget -= len(plain)
                    if text_budget < 0:
                        raise ValueError(LIMIT)
                    if name in targets:
                        offsets.setdefault((name, ""), offset)
                        fragments = targets[name] & parser.anchors.keys()
                        pending = iter(sorted((parser.anchors[f], f) for f in fragments))
                        marker = next(pending, None)
                        units = offset
                        for i, part in enumerate(parser.parts):
                            while marker is not None and marker[0] == i:
                                offsets.setdefault((name, marker[1]), units)
                                marker = next(pending, None)
                            units += sum(not c.isspace() for c in part)
                    offset += sum(not c.isspace() for c in plain)
                    chapters.append(plain)
            if not chapters:
                raise ValueError("No se encontró texto de lectura en el EPUB.")
            result = title, "\n\n".join(chapters), len(chapters)
            if with_toc:
                return (*result, [[label, offsets[(path, frag)]] for path, frag, label in toc
                                  if (path, frag) in offsets and offsets[(path, frag)] < offset])
            return result
    except (KeyError, BadZipFile, ET.ParseError, StopIteration, UnicodeError, NotImplementedError, OSError, RuntimeError) as exc:
        raise ValueError(INVALID) from exc
