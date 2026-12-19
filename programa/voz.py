"""Voz local opcional do Projeto Noelle — falar e ouvir sem nuvem.

Desligada por padrão (``voz_ativada: false`` no config.json). Nada é baixado
ou instalado automaticamente; as opções abaixo são gratuitas:

FALAR (texto -> voz)
- Windows: usa a voz SAPI já instalada no sistema, via PowerShell oculto
  (sem janela, sem instalar nada). Escolha uma voz em português nas
  Configurações do Windows > Hora e idioma > Fala.
- Alternativa multiplataforma: ``pip install pyttsx3`` (gratuito, offline).

OUVIR (voz -> texto)
- ``pip install faster-whisper`` (gratuito, offline; baixa o modelo Whisper
  na primeira utilização — por isso só instale quando quiser).
- Grave um .wav (Gravador de Voz do Windows, por exemplo) e rode:
  ``python programa/<arquivo>.py --ouvir gravacao.wav``

Detalhes em docs/voz-local.md.
"""

import subprocess
import sys


def falar(texto: str) -> bool:
    """Fala o texto com a voz local. Retorna True se conseguiu."""
    try:
        import pyttsx3  # opcional, se instalado
        motor = pyttsx3.init()
        motor.say(texto)
        motor.runAndWait()
        return True
    except Exception:
        pass
    if sys.platform.startswith("win"):
        # SAPI do Windows, PowerShell sem janela (não rouba foco).
        comando = (
            "Add-Type -AssemblyName System.Speech; "
            "$v = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$v.Speak([Console]::In.ReadToEnd())"
        )
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden",
                 "-Command", comando],
                input=texto, text=True, timeout=120, check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return True
        except Exception as erro:
            print(f"(voz local indisponível: {erro})")
            return False
    print("(voz local: instale pyttsx3 para falar neste sistema)")
    return False


def transcrever(caminho_wav: str) -> str:
    """Transcreve um .wav com faster-whisper local (opcional)."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return ("Transcrição local ainda não instalada. Para ativar (gratuito, "
                "offline depois do download do modelo):\n"
                "    pip install faster-whisper\n"
                "Veja docs/voz-local.md. Nada foi baixado automaticamente.")
    modelo = WhisperModel("small", device="auto", compute_type="auto")
    segmentos, _ = modelo.transcribe(caminho_wav, language="pt")
    return " ".join(segmento.text.strip() for segmento in segmentos).strip()
