from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from app.helpers.material_resolver import (
    MaterialResolver,
    SOFA_WIDTH_PER_SEAT_M,
)
from app.models.room_input import RoomFormInput
from app.models.simulation_plan import AcousticSimulationPlan


def _overlay_on_wall(
    plan: AcousticSimulationPlan,
    material_name: str,
) -> tuple[str | None, float]:
    for wall_name in ("west", "east", "south", "north"):
        surface = getattr(plan.surfaces, wall_name)
        for overlay in surface.overlays:
            if overlay.material_name == material_name:
                return wall_name, overlay.coverage_ratio

    return None, 0.0


def _add_box_wireframe(
    ax,
    length_m: float,
    width_m: float,
    height_m: float,
) -> None:
    corners = np.array(
        [
            [0, 0, 0],
            [length_m, 0, 0],
            [length_m, width_m, 0],
            [0, width_m, 0],
            [0, 0, height_m],
            [length_m, 0, height_m],
            [length_m, width_m, height_m],
            [0, width_m, height_m],
        ]
    )
    edges = [
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 0),
        (4, 5),
        (5, 6),
        (6, 7),
        (7, 4),
        (0, 4),
        (1, 5),
        (2, 6),
        (3, 7),
    ]
    for start, end in edges:
        ax.plot(
            [corners[start, 0], corners[end, 0]],
            [corners[start, 1], corners[end, 1]],
            [corners[start, 2], corners[end, 2]],
            color="#333333",
            linewidth=1.0,
        )

    floor = [
        [
            [0, 0, 0],
            [length_m, 0, 0],
            [length_m, width_m, 0],
            [0, width_m, 0],
        ]
    ]
    ax.add_collection3d(
        Poly3DCollection(
            floor,
            facecolor="#f5f0e6",
            edgecolor="none",
            alpha=0.4,
        )
    )


def _add_wall_patch(
    ax,
    wall: str,
    length_m: float,
    width_m: float,
    height_m: float,
    span_start: float,
    span_size: float,
    color: str,
) -> None:
    if wall == "north":
        verts = [
            [
                [span_start, width_m, 0],
                [span_start + span_size, width_m, 0],
                [span_start + span_size, width_m, height_m * 0.45],
                [span_start, width_m, height_m * 0.45],
            ]
        ]
    elif wall == "south":
        verts = [
            [
                [span_start, 0, 0],
                [span_start + span_size, 0, 0],
                [span_start + span_size, 0, height_m * 0.45],
                [span_start, 0, height_m * 0.45],
            ]
        ]
    elif wall == "east":
        verts = [
            [
                [length_m, span_start, 0],
                [length_m, span_start + span_size, 0],
                [length_m, span_start + span_size, height_m * 0.6],
                [length_m, span_start, height_m * 0.6],
            ]
        ]
    else:
        verts = [
            [
                [0, span_start, 0],
                [0, span_start + span_size, 0],
                [0, span_start + span_size, height_m * 0.6],
                [0, span_start, height_m * 0.6],
            ]
        ]

    ax.add_collection3d(
        Poly3DCollection(
            verts,
            facecolor=color,
            edgecolor="#333333",
            linewidth=0.6,
            alpha=0.85,
        )
    )


def _facing_arrow(
    ax,
    x: float,
    y: float,
    z: float,
    dy: float,
    color: str,
) -> None:
    ax.quiver(
        x,
        y,
        z,
        0,
        dy,
        0,
        color=color,
        linewidth=1.2,
        arrow_length_ratio=0.35,
    )


def generate_room_diagram(
    plan: AcousticSimulationPlan,
    room_input: RoomFormInput,
    output_path: Path,
    wall_label: str,
    floor_label: str,
    ceiling_label: str,
) -> str:
    """
    Basic 3D bird's-eye view. Default layout: speaker near south wall facing
    north, listener at center facing south toward the speaker.
    """
    _ = wall_label, floor_label, ceiling_label

    dims = plan.room_dimensions
    length_m = dims.length_m
    width_m = dims.width_m
    height_m = dims.height_m

    listener = plan.listener_position
    speaker = plan.speaker_position

    glass_wall, glass_coverage = _overlay_on_wall(
        plan,
        MaterialResolver.GLASS_MATERIAL_NAME,
    )
    sofa_coverage = _overlay_on_wall(
        plan,
        MaterialResolver.SOFA_MATERIAL_NAME,
    )[1]

    if room_input.sofa_seats > 0:
        sofa_width_m = min(
            room_input.sofa_seats * SOFA_WIDTH_PER_SEAT_M,
            length_m,
        )
    else:
        sofa_width_m = 0.0

    output_path.parent.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(4, 3.5))
    ax = fig.add_subplot(111, projection="3d")

    _add_box_wireframe(ax, length_m, width_m, height_m)

    if sofa_coverage > 0 and sofa_width_m > 0:
        _add_wall_patch(
            ax,
            wall="north",
            length_m=length_m,
            width_m=width_m,
            height_m=height_m,
            span_start=(length_m - sofa_width_m) / 2,
            span_size=sofa_width_m,
            color="#8b5e3c",
        )

    if glass_wall and glass_coverage > 0:
        if glass_wall in {"north", "south"}:
            span_size = glass_coverage * length_m
            span_start = (length_m - span_size) / 2
        else:
            span_size = glass_coverage * width_m
            span_start = (width_m - span_size) / 2

        _add_wall_patch(
            ax,
            wall=glass_wall,
            length_m=length_m,
            width_m=width_m,
            height_m=height_m,
            span_start=span_start,
            span_size=span_size,
            color="#8ecae6",
        )

    ax.scatter(
        listener.x_m,
        listener.y_m,
        listener.z_m,
        color="#2a9d8f",
        s=40,
        depthshade=False,
        label="Listener",
    )
    ax.scatter(
        speaker.x_m,
        speaker.y_m,
        speaker.z_m,
        color="#e76f51",
        s=40,
        depthshade=False,
        label="Speaker",
    )

    listening_distance_m = float(
        np.sqrt(
            (listener.x_m - speaker.x_m) ** 2
            + (listener.y_m - speaker.y_m) ** 2
        )
    )

    ax.plot(
        [speaker.x_m, listener.x_m],
        [speaker.y_m, listener.y_m],
        [speaker.z_m, listener.z_m],
        color="#555555",
        linewidth=1.0,
        linestyle="--",
    )

    arrow_len = min(0.8, listening_distance_m * 0.25)
    _facing_arrow(
        ax,
        speaker.x_m,
        speaker.y_m,
        speaker.z_m,
        dy=arrow_len,
        color="#e76f51",
    )
    _facing_arrow(
        ax,
        listener.x_m,
        listener.y_m,
        listener.z_m,
        dy=-arrow_len,
        color="#2a9d8f",
    )

    mid_x = (listener.x_m + speaker.x_m) / 2
    mid_y = (listener.y_m + speaker.y_m) / 2
    mid_z = (listener.z_m + speaker.z_m) / 2
    ax.text(
        mid_x,
        mid_y,
        mid_z + 0.15,
        f"{listening_distance_m:.1f} m",
        fontsize=7,
        color="#333333",
    )

    ax.set_xlim(0, length_m)
    ax.set_ylim(0, width_m)
    ax.set_zlim(0, height_m)
    ax.set_box_aspect((length_m, width_m, height_m))
    ax.view_init(elev=28, azim=-125)
    ax.set_xlabel("Length (m)", fontsize=7)
    ax.set_ylabel("Width (m)", fontsize=7)
    ax.set_zlabel("Height (m)", fontsize=7)
    ax.set_title(
        f"Room {length_m:.1f} × {width_m:.1f} × {height_m:.1f} m",
        fontsize=10,
        fontweight="bold",
    )
    ax.legend(loc="upper left", fontsize=7)
    ax.grid(False)

    fig.tight_layout()
    fig.savefig(output_path, dpi=120, bbox_inches="tight")
    plt.close(fig)

    return str(output_path)
