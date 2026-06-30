from pathlib import Path


def load_skill_text(path: str) -> str:
    skill_path = Path(path)
    if not skill_path.exists():
        raise FileNotFoundError(f"Skill 文件不存在: {path}")
    return skill_path.read_text(encoding="utf-8")
    