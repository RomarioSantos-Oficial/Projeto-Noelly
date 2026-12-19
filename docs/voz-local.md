# Voz local (opcional, gratuita, sem nuvem)

Desligada por padrão: `"voz_ativada": false` em `programa/config.json`.
Nada é baixado ou instalado automaticamente.

## Falar

- Windows: usa a voz SAPI já instalada (PowerShell oculto, sem janela).
  Escolha uma voz em português em Configurações > Hora e idioma > Fala.
- Teste: `python programa/assistente.py --falar "oi, tudo bem?"`
- Para falar sempre: mude `voz_ativada` para `true` no config.
- Alternativa: `pip install pyttsx3` (gratuito, offline).

## Ouvir

- Instale quando quiser: `pip install faster-whisper` (gratuito; o modelo
  Whisper é baixado na primeira utilização e depois roda offline).
- Grave um `.wav` e rode: `python programa/assistente.py --ouvir gravacao.wav`
