import subprocess


def kill_displays_and_chrome() -> None:
    try:
        subprocess.run(["pkill", "-f", "chrom"])
        subprocess.run(["pkill", "-f", "display"])
    except:
        pass
