
set shell := ["powershell.exe", "-c"]

# Show available commands
[group("General")]
default:
    just --list

# Up MediaMTX and FFmpeg RTSP streams
up:
    Start-Process "./mediamtx/mediamtx.exe" -ArgumentList "./mediamtx/config.yml"
    Start-Sleep 10
    uv run video-to-rtsp/main.py