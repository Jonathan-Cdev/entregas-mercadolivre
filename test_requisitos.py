"""requirements.txt precisa exigir uma versão do Streamlit que tenha os recursos usados pelo app."""
import re
from pathlib import Path

REQUISITOS = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8")


def test_streamlit_minimo_tem_download_sob_demanda():
    """st.download_button(data=<função>, on_click="ignore") existe a partir da 1.52."""
    m = re.search(r"^streamlit>=(\d+)\.(\d+)", REQUISITOS, re.MULTILINE)
    assert m, "requirements.txt precisa de 'streamlit>=X.Y'"
    assert (int(m.group(1)), int(m.group(2))) >= (1, 52)
