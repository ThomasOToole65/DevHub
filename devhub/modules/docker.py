from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from prompt_toolkit import prompt as pt_prompt
from rich.table import Table

from devhub.config import load_config
from devhub.ui import console, print_error, print_module_header

COMPOSE_FILENAMES = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")


@dataclass(frozen=True)
class ContainerEntry:
    id: str
    name: str
    image: str
    status: str


@dataclass(frozen=True)
class ImageEntry:
    id: str
    repository: str
    tag: str
    size: str


@dataclass(frozen=True)
class ComposeProject:
    name: str
    path: Path
    compose_file: Path


def _docker_available() -> bool:
    try:
        result = subprocess.run(["docker", "info"], capture_output=True, text=True, timeout=10)
    except FileNotFoundError:
        print_error("Docker is not installed or not on PATH.")
        return False
    except subprocess.TimeoutExpired:
        print_error("Timed out contacting the Docker daemon.")
        return False

    if result.returncode != 0:
        print_error("Docker daemon is not running (or not accessible). Start Docker and try again.")
        return False

    return True


def _docker_capture(*args: str) -> str | None:
    try:
        result = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        print_error("Docker is not installed or not on PATH.")
        return None
    except subprocess.TimeoutExpired:
        print_error(f"docker {' '.join(args)} timed out.")
        return None

    if result.returncode != 0:
        print_error((result.stderr or "").strip() or f"docker {' '.join(args)} failed.")
        return None

    return result.stdout


def _docker_stream(*args: str, timeout: float | None = 300) -> int | None:
    try:
        result = subprocess.run(["docker", *args], timeout=timeout)
    except FileNotFoundError:
        print_error("Docker is not installed or not on PATH.")
        return None
    except subprocess.TimeoutExpired:
        print_error(f"docker {' '.join(args)} timed out.")
        return None

    return result.returncode


def _docker_status(message: str, *args: str, timeout: float = 300) -> bool:
    """Run a slow, non-interactive docker command behind a spinner instead of
    streaming its raw output, then report success/failure."""
    with console.status(f"[cyan]{message}[/cyan]", spinner="dots"):
        try:
            result = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
        except FileNotFoundError:
            print_error("Docker is not installed or not on PATH.")
            return False
        except subprocess.TimeoutExpired:
            print_error(f"docker {' '.join(args)} timed out.")
            return False

    if result.returncode != 0:
        print_error((result.stderr or "").strip() or f"docker {' '.join(args)} failed.")
        return False

    console.print(f"[green]{message} done.[/green]")
    return True


def _prompt(message: str) -> str | None:
    try:
        return pt_prompt(message).strip()
    except KeyboardInterrupt:
        return ""
    except EOFError:
        return None


# --- Containers -----------------------------------------------------------


def _list_containers(all_containers: bool) -> list[ContainerEntry]:
    args = ["ps", "--format", "{{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}"]
    if all_containers:
        args.insert(1, "-a")

    output = _docker_capture(*args)
    if output is None:
        return []

    entries = []
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) == 4:
            entries.append(ContainerEntry(*parts))
    return entries


def _render_containers(entries: list[ContainerEntry]) -> None:
    table = Table(title="Containers")
    table.add_column("#", justify="right", style="bold cyan")
    table.add_column("Name", style="bold")
    table.add_column("Image")
    table.add_column("Status")
    table.add_column("ID", style="dim")

    for index, entry in enumerate(entries, start=1):
        table.add_row(str(index), entry.name, entry.image, entry.status, entry.id)

    console.print(table)


def _shell_into(container_id: str) -> None:
    returncode = _docker_stream("exec", "-it", container_id, "bash", timeout=None)
    if returncode in (126, 127):
        console.print("[dim]bash not available in this container, trying sh...[/dim]")
        _docker_stream("exec", "-it", container_id, "sh", timeout=None)


def _container_action_menu(entry: ContainerEntry) -> None:
    while True:
        console.print(f"[bold]{entry.name}[/bold] [dim]({entry.status})[/dim]")
        console.print("[1] start  [2] stop  [3] restart  [4] logs  [5] shell   /back")
        choice = _prompt("action > ")
        if choice is None or choice == "/back":
            return
        if choice == "1":
            _docker_stream("start", entry.id)
        elif choice == "2":
            _docker_stream("stop", entry.id)
        elif choice == "3":
            _docker_stream("restart", entry.id)
        elif choice == "4":
            _docker_stream("logs", "--tail", "50", entry.id)
        elif choice == "5":
            _shell_into(entry.id)
        elif choice:
            print_error(f"Invalid selection: {choice}")


def _containers_menu(all_containers: bool) -> None:
    while True:
        entries = _list_containers(all_containers)
        if not entries:
            print_error("No containers found.")
            return

        _render_containers(entries)
        choice = _prompt("container # or /back: ")
        if choice is None or choice == "/back":
            return
        if not choice:
            continue
        if not choice.isdigit() or not (1 <= int(choice) <= len(entries)):
            print_error(f"Invalid selection: {choice}")
            continue

        _container_action_menu(entries[int(choice) - 1])


# --- Images -----------------------------------------------------------


def _list_images() -> list[ImageEntry]:
    output = _docker_capture("images", "--format", "{{.ID}}\t{{.Repository}}\t{{.Tag}}\t{{.Size}}")
    if output is None:
        return []

    entries = []
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) == 4:
            entries.append(ImageEntry(*parts))
    return entries


def _render_images(entries: list[ImageEntry]) -> None:
    table = Table(title="Images")
    table.add_column("#", justify="right", style="bold cyan")
    table.add_column("Repository", style="bold")
    table.add_column("Tag")
    table.add_column("Size")
    table.add_column("ID", style="dim")

    for index, entry in enumerate(entries, start=1):
        table.add_row(str(index), entry.repository, entry.tag, entry.size, entry.id)

    console.print(table)


def _run_image(entry: ImageEntry, default_network: str) -> None:
    name = _prompt("container name (blank for auto): ")
    if name is None:
        return
    ports = _prompt("port mapping e.g. 8080:80 (blank for none): ")
    if ports is None:
        return

    image_ref = entry.id if entry.tag in (None, "<none>") else f"{entry.repository}:{entry.tag}"

    args = ["run", "-d"]
    if name:
        args += ["--name", name]
    if ports:
        args += ["-p", ports]
    if default_network:
        args += ["--network", default_network]
    args.append(image_ref)

    _docker_stream(*args)


def _image_action_menu(entry: ImageEntry, default_network: str) -> None:
    while True:
        console.print(f"[bold]{entry.repository}:{entry.tag}[/bold]")
        console.print("[1] pull  [2] remove  [3] run   /back")
        choice = _prompt("action > ")
        if choice is None or choice == "/back":
            return
        if choice == "1":
            if entry.tag in (None, "<none>"):
                print_error("Cannot pull an untagged image.")
            else:
                image_ref = f"{entry.repository}:{entry.tag}"
                _docker_status(f"Pulling {image_ref}...", "pull", image_ref)
        elif choice == "2":
            _docker_stream("rmi", entry.id)
            return
        elif choice == "3":
            _run_image(entry, default_network)
        elif choice:
            print_error(f"Invalid selection: {choice}")


def _images_menu(default_network: str) -> None:
    while True:
        entries = _list_images()
        if not entries:
            print_error("No images found.")
            return

        _render_images(entries)
        choice = _prompt("image # or /back: ")
        if choice is None or choice == "/back":
            return
        if not choice:
            continue
        if not choice.isdigit() or not (1 <= int(choice) <= len(entries)):
            print_error(f"Invalid selection: {choice}")
            continue

        _image_action_menu(entries[int(choice) - 1], default_network)


# --- Compose projects -------------------------------------------------


def _discover_compose_projects(compose_dirs: list[str]) -> list[ComposeProject]:
    projects = []
    for directory in compose_dirs:
        dir_path = Path(directory).expanduser()
        if not dir_path.is_dir():
            continue
        for filename in COMPOSE_FILENAMES:
            compose_file = dir_path / filename
            if compose_file.is_file():
                projects.append(ComposeProject(dir_path.name, dir_path, compose_file))
                break
    return projects


def _render_compose_projects(projects: list[ComposeProject]) -> None:
    table = Table(title="Compose Projects")
    table.add_column("#", justify="right", style="bold cyan")
    table.add_column("Name", style="bold")
    table.add_column("Path", style="dim")

    for index, project in enumerate(projects, start=1):
        table.add_row(str(index), project.name, str(project.path))

    console.print(table)


def _compose_command(project: ComposeProject, *args: str) -> None:
    try:
        subprocess.run(
            ["docker", "compose", "-f", str(project.compose_file), *args],
            cwd=project.path,
            timeout=300,
        )
    except FileNotFoundError:
        print_error("Docker is not installed or not on PATH.")
    except subprocess.TimeoutExpired:
        print_error(f"docker compose {' '.join(args)} timed out.")


def _compose_status(project: ComposeProject, message: str, *args: str) -> None:
    with console.status(f"[cyan]{message}[/cyan]", spinner="dots"):
        try:
            result = subprocess.run(
                ["docker", "compose", "-f", str(project.compose_file), *args],
                cwd=project.path,
                capture_output=True,
                text=True,
                timeout=300,
            )
        except FileNotFoundError:
            print_error("Docker is not installed or not on PATH.")
            return
        except subprocess.TimeoutExpired:
            print_error(f"docker compose {' '.join(args)} timed out.")
            return

    if result.returncode != 0:
        print_error((result.stderr or "").strip() or f"docker compose {' '.join(args)} failed.")
        return

    console.print(f"[green]{message} done.[/green]")
    if result.stdout.strip():
        console.print(result.stdout.strip())


def _compose_action_menu(project: ComposeProject) -> None:
    while True:
        console.print(f"[bold]{project.name}[/bold] [dim]({project.path})[/dim]")
        console.print("[1] up  [2] down  [3] logs  [4] ps   /back")
        choice = _prompt("action > ")
        if choice is None or choice == "/back":
            return
        if choice == "1":
            _compose_status(project, "Starting services...", "up", "-d")
        elif choice == "2":
            _compose_status(project, "Stopping services...", "down")
        elif choice == "3":
            _compose_command(project, "logs", "--tail", "50")
        elif choice == "4":
            _compose_command(project, "ps")
        elif choice:
            print_error(f"Invalid selection: {choice}")


def _compose_menu(compose_dirs: list[str]) -> None:
    while True:
        projects = _discover_compose_projects(compose_dirs)
        if not projects:
            print_error("No compose projects found. Add directories to docker.compose_dirs via /config.")
            return

        _render_compose_projects(projects)
        choice = _prompt("project # or /back: ")
        if choice is None or choice == "/back":
            return
        if not choice:
            continue
        if not choice.isdigit() or not (1 <= int(choice) <= len(projects)):
            print_error(f"Invalid selection: {choice}")
            continue

        _compose_action_menu(projects[int(choice) - 1])


# --- Top-level menu -----------------------------------------------------


def run() -> None:
    print_module_header("Docker")

    if not _docker_available():
        return

    cfg = load_config()

    while True:
        console.print("[1] Running containers  [2] All containers  [3] Images  [4] Compose projects   /back")
        choice = _prompt("docker > ")
        if choice is None or choice == "/back":
            return
        if choice == "1":
            _containers_menu(all_containers=False)
        elif choice == "2":
            _containers_menu(all_containers=True)
        elif choice == "3":
            _images_menu(cfg.docker.default_network)
        elif choice == "4":
            _compose_menu(cfg.docker.compose_dirs)
        elif choice:
            print_error(f"Invalid selection: {choice}")
