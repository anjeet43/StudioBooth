import subprocess
import config


def print_file(path, copies=1):
    if type(copies) is not int or copies not in (1, 2, 3):
        raise ValueError("Choose one, two or three copies.")
    args = ["lp", "-n", str(copies)]
    if config.PRINTER:
        args += ["-d", config.PRINTER]
    args += ["-o", f"media=Custom.{config.WIDTH_IN:g}x{config.HEIGHT_IN:g}in",
             "-o", "print-scaling=none", "-o", f"ppi={config.DPI}",
             "-o", "orientation-requested=3", str(path)]
    result = subprocess.run(args, capture_output=True, text=True, timeout=30, check=True)
    return result.stdout.strip()
