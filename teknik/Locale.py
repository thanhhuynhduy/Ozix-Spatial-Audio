"""Interface language helpers (English only)."""
from pathlib import Path
import json

import UserEQ

CATALOG = json.loads((Path(__file__).parent / 'translations.json').read_text(encoding='utf-8'))['en']
ORDERED = sorted(CATALOG, key=len, reverse=True)
LANGUAGES = {'English': 'en'}


class Language:
    def __init__(self, path):
        self.path = Path(path)
        self.code = 'en'
        self.callbacks = []

    def t(self, text):
        text = str(text)
        if not text:
            return text
        if text in CATALOG:
            return CATALOG[text]
        if '\n' in text:
            return '\n'.join(self.t(line) for line in text.split('\n'))
        return text

    def set(self, code):
        if code not in LANGUAGES.values():
            raise ValueError('Unsupported interface language')
        UserEQ.atomic_json(self.path, {'language': code})
        self.code = code
        for callback in list(self.callbacks):
            callback()

    def dialogs(self, module):
        language = self

        class Dialogs:
            def __getattr__(self, name):
                def call(title, message, **kwargs):
                    return getattr(module, name)(language.t(title), language.t(message), **kwargs)
                return call

        return Dialogs()
