import argparse
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

# Импортируем компоненты rich
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table

console = Console()


def natural_sort_key(filename):
    """Естественная сортировка (числа сравниваются как числа, а не строки)"""
    return [
        int(c) if c.isdigit() else c.lower() for c in re.split(r"(\d+)", str(filename))
    ]


def get_video_files(pattern="fire_video_*.mp4"):
    """Получение отсортированного списка видеофайлов"""
    files = Path(__file__).parent.glob(pattern)
    return sorted(files, key=natural_sort_key)


def video_to_rtsp(camera_name, video_file):
    """Запуск одного RTSP потока"""
    rtsp_url = f"rtsp://localhost:8554/{camera_name}"
    cmd = [
        "ffmpeg",
        "-re",
        "-stream_loop",
        "-1",
        "-i",
        str(video_file),
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-tune",
        "zerolatency",
        "-bf",
        "0",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-f",
        "rtsp",
        rtsp_url,
    ]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description="Запуск RTSP потоков из видеофайлов")
    parser.add_argument("-n", "--count", type=int, help="Количество видео для запуска")
    parser.add_argument(
        "--pattern", type=str, default="fire_video_*.mp4", help="Маска поиска"
    )

    args = parser.parse_args()
    video_files = get_video_files(args.pattern)

    if not video_files:
        console.print(
            Panel(
                f"[bold red]Ошибка:[/bold red] Не найдено файлов с маской [yellow]{args.pattern}[/yellow]"
            )
        )
        return

    if args.count and args.count < len(video_files):
        video_files = video_files[: args.count]

    console.print(
        f"\n[bold blue]🚀 Обнаружено видеофайлов:[/bold blue] {len(video_files)}"
    )

    processes = []

    # Используем Live для красивого отображения процесса запуска
    with Live(console=console, refresh_per_second=4) as live:
        for i, video_file in enumerate(video_files, 1):
            camera_name = f"camera_{i}"
            rtsp_url = f"rtsp://localhost:8554/{camera_name}"

            live.update(
                f"[bold yellow]Запуск {i}/{len(video_files)}:[/bold yellow] [green]{video_file.name}[/green]..."
            )

            try:
                process = video_to_rtsp(camera_name, video_file)
                processes.append(
                    {
                        "id": i,
                        "name": camera_name,
                        "file": video_file.name,
                        "url": rtsp_url,
                        "proc": process,
                    }
                )
                time.sleep(0.3)
            except Exception as e:
                console.print(f"[red]❌ Ошибка запуска {video_file.name}: {e}[/red]")

    # Вывод итоговой таблицы
    table = Table(
        title="\nАктивные RTSP трансляции",
        title_style="bold magenta",
        border_style="blue",
    )
    table.add_column("№", justify="center", style="cyan")
    table.add_column("Камера", style="green")
    table.add_column("Файл", style="yellow")
    table.add_column("RTSP URL", style="white", no_wrap=True)

    for p in processes:
        table.add_row(str(p["id"]), p["name"], p["file"], p["url"])

    console.print(table)
    console.print(
        Panel(
            "[bold green]Все потоки запущены![/bold green]\nНажмите [bold red]Ctrl+C[/bold red] для остановки.",
            expand=False,
        )
    )

    def signal_handler(sig, frame):
        console.print("\n[bold red]🛑 Останавливаем все потоки...[/bold red]")
        for p in processes:
            if p["proc"].poll() is None:
                console.print(f"  [dim]Завершение {p['name']}...[/dim]")
                p["proc"].terminate()
                try:
                    p["proc"].wait(timeout=3)
                except Exception:
                    p["proc"].kill()
        console.print("[bold green]✨ Все процессы успешно завершены.[/bold green]")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        while True:
            # Проверяем, не «упал» ли какой-то процесс
            for p in processes:
                if p["proc"].poll() is not None:
                    console.print(
                        f"[bold red]⚠️  Внимание: Поток {p['name']} неожиданно остановился![/bold red]"
                    )
                    processes.remove(p)
            time.sleep(2)
    except KeyboardInterrupt:
        signal_handler(None, None)


if __name__ == "__main__":
    main()
