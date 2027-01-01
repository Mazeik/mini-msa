"""Deixa os testes enxergarem a pasta src, de onde quer que o pytest seja chamado."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
