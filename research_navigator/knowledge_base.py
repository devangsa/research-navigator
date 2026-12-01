import json
import os
from pathlib import Path
from contextlib import contextmanager
from filelock import FileLock
from .schema import KnowledgeBase, SchemaGapProposal

DEFAULT_DATA = Path(__file__).resolve().parents[1] / 'data'

def atomic_write(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)

class Store:
    def __init__(self, directory=DEFAULT_DATA):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.lock = FileLock(str(self.directory / '.store.lock'))

    @contextmanager
    def transaction(self):
        with self.lock:
            journal = self.directory / '.approval-journal.json'
            if journal.exists():
                payload = json.loads(journal.read_text(encoding='utf-8'))
                self.write('kb.json', payload['kb'])
                self.write('pending_proposals.json', payload['proposals'])
                journal.unlink()
            yield

    def read(self, name, default=None):
        path = self.directory / name
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default

    def write(self, name, value):
        atomic_write(self.directory / name, value)

    def kb(self):
        return KnowledgeBase.model_validate(self.read('kb.json'))

    def proposals(self):
        return [SchemaGapProposal.model_validate(p) for p in self.read('pending_proposals.json', [])]
