from pathlib import Path


def list_dir(path : Path = '.'):
    path = Path(path).resolve()
    for paths in path.rglob('*'):
        print(paths)
if __name__ == "__main__":        
 list_dir()