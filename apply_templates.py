# Quick-start script: copy templates into a project
# Usage: python apply_templates.py <project-folder>
# Example: python apply_templates.py 01-model-regression-detection

import sys
import shutil
from pathlib import Path


def apply_templates(project_dir: str):
    """Copy all templates into a project directory."""
    project_path = Path(project_dir).resolve()
    if not project_path.exists():
        print(f"❌ Directory not found: {project_path}")
        sys.exit(1)

    templates_dir = Path(__file__).parent / "templates"
    if not templates_dir.exists():
        print(f"❌ Templates directory not found: {templates_dir}")
        sys.exit(1)

    print(f"📁 Applying templates to: {project_path.name}")
    print()

    # Files to copy (source -> destination name)
    files = [
        ("pyproject.toml", "pyproject.toml"),
        ("LICENSE", "LICENSE"),
        ("Makefile", "Makefile"),
        ("ARCHITECTURE.md", "ARCHITECTURE.md"),
        ("CONTRIBUTING.md", "CONTRIBUTING.md"),
        ("CHANGELOG.md", "CHANGELOG.md"),
        ("PRODUCTION_READINESS.md", "PRODUCTION_READINESS.md"),
        ("SECURITY.md", "SECURITY.md"),
        ("BENCHMARKS.md", "BENCHMARKS.md"),
    ]

    for src_name, dst_name in files:
        src = templates_dir / src_name
        dst = project_path / dst_name
        if dst.exists():
            print(f"  ⚠️  Skipped (already exists): {dst_name}")
        else:
            shutil.copy2(src, dst)
            print(f"  ✅ Created: {dst_name}")

    # Copy tests directory
    tests_src = templates_dir / "tests"
    tests_dst = project_path / "tests"
    if tests_dst.exists():
        print(f"  ⚠️  Skipped (already exists): tests/")
    else:
        shutil.copytree(tests_src, tests_dst)
        print(f"  ✅ Created: tests/")

    # Create .github/workflows if not exists
    github_dir = project_path / ".github" / "workflows"
    github_dir.mkdir(parents=True, exist_ok=True)
    ci_src = templates_dir / ".github" / "workflows" / "ci.yml"
    ci_dst = github_dir / "ci.yml"
    if ci_dst.exists():
        print(f"  ⚠️  Skipped (already exists): .github/workflows/ci.yml")
    else:
        shutil.copy2(ci_src, ci_dst)
        print(f"  ✅ Created: .github/workflows/ci.yml")

    print()
    print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"Next steps for {project_path.name}:")
    print(f"  1. Edit pyproject.toml — change name, description, dependencies")
    print(f"  2. Edit tests/ — add real tests for your project logic")
    print(f"  3. Edit .github/workflows/ci.yml — update project name, commands")
    print(f"  4. Edit Makefile — update run/test commands")
    print(f"  5. Edit LICENSE — add your name and year")
    print(f"  6. Edit ARCHITECTURE.md — add your design decisions")
    print(f"  7. Run: make all")
    print(f"  8. Push to GitHub and watch CI turn green")
    print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python apply_templates.py <project-folder>")
        print("Example: python apply_templates.py 01-model-regression-detection")
        sys.exit(1)

    apply_templates(sys.argv[1])
