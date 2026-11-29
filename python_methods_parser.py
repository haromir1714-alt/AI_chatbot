"""Python 공식 문서의 list 메서드 정의를 추출한다. 기본 모듈 전용."""
from html.parser import HTMLParser
import re


class MethodParser(HTMLParser):
    """id 유무와 무관하게 표시 서명에서 메서드를 식별한다."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.methods = {}
        self._depth = 0
        self._phase = None
        self._hint = ""
        self._signature = []
        self._description = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self._depth and tag in {"script", "style", "noscript", "nav"}:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "dl":
            if self._depth:
                self._depth += 1
            elif "method" in attrs.get("class", "").split():
                self._depth = 1
                self._phase = None
                self._hint = ""
                self._signature = []
                self._description = []
            return
        if self._depth == 1 and tag == "dt":
            self._hint = attrs.get("id", "")
            self._phase = "signature"
        elif self._depth == 1 and tag == "dd":
            self._phase = "description"
        elif self._depth and self._phase == "description":
            if tag in {"p", "br", "li", "pre"}:
                self._description.append(" ")

    def handle_endtag(self, tag):
        if self._skip:
            if tag in {"script", "style", "noscript", "nav"}:
                self._skip -= 1
            return
        if tag == "dl" and self._depth:
            self._depth -= 1
            if self._depth == 0:
                self._finish()
                self._phase = None
            return
        if self._depth == 1 and tag in {"dt", "dd"}:
            self._phase = None
        elif self._depth and self._phase == "description":
            if tag in {"p", "li", "pre"}:
                self._description.append(" ")

    def handle_data(self, data):
        if not self._depth or self._skip:
            return
        if self._phase == "signature":
            self._signature.append(data)
        elif self._phase == "description":
            self._description.append(data)

    def _finish(self):
        clean = lambda parts: re.sub(
            r"\s+", " ", "".join(parts).replace("¶", "")
        ).strip()
        signature = clean(self._signature)
        description = clean(self._description)
        match = re.match(r"^list\.\s*([A-Za-z_][A-Za-z_0-9]*)\s*\(", signature)
        if not match or not description:
            return
        name = "list." + match.group(1)
        # ID가 있을 때도 표시 서명과 모순되는 정의는 거부한다.
        if re.fullmatch(r"list\.[A-Za-z_][A-Za-z_0-9]*", self._hint):
            if self._hint != name:
                raise ValueError("Method ID and displayed signature disagree.")
        block = signature + "\n" + description
        if name in self.methods and self.methods[name] != block:
            raise ValueError("Conflicting duplicate method definition: " + name)
        self.methods[name] = block
