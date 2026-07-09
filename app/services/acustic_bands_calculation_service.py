import logging

import numpy as np
import pyroomacoustics as pra

from app.configs.acustic_simulation_config import (
    DEFAULT_SIMULATION_CONFIG,
    FREQUENCY_BANDS,
    AcousticSimulationConfig,
)
from app.helpers.material_resolver import blend_materials
from app.logging_config import request_logger
from app.models.entities import FrequencyBandResult
from app.models.simulation_plan import AcousticSimulationPlan, SurfacePlan

EPSILON = 1e-12

logger = logging.getLogger(__name__)


class AcousticBandCalculationService:
    """
    Runs the pyroomacoustics simulation from a fully resolved
    AcousticSimulationPlan (produced by the LLM mapping service).
    """

    def calculate(
        self,
        plan: AcousticSimulationPlan,
        config: AcousticSimulationConfig = (
            DEFAULT_SIMULATION_CONFIG
        ),
        request_id: str = "-",
    ) -> list[FrequencyBandResult]:
        log = request_logger(logger, request_id)

        try:
            frequencies, gain_db = self._calculate_frequency_response(
                plan=plan,
                config=config,
                log=log,
            )
        except Exception:
            log.exception("acoustic_simulation_failed")
            raise

        return self._aggregate_bands(
            frequencies=frequencies,
            gain_db=gain_db,
            config=config,
        )

    def _build_surface_material(
        self,
        surface_name: str,
        surface_plan: SurfacePlan,
    ) -> pra.Material:
        material = pra.Material(
            energy_absorption=surface_plan.base_material_name,
        )

        for overlay in surface_plan.overlays:
            material = blend_materials(
                base_material=material,
                overlay_material=pra.Material(
                    energy_absorption=overlay.material_name,
                ),
                coverage_ratio=overlay.coverage_ratio,
                description=(
                    overlay.description
                    or f"{surface_name} with {overlay.material_name}"
                ),
            )

        return material

    def _build_room(
        self,
        plan: AcousticSimulationPlan,
        config: AcousticSimulationConfig,
    ) -> pra.ShoeBox:
        surfaces = plan.surfaces

        # ShoeBox accepts a dict of ready Material objects; make_materials
        # only accepts raw descriptors, and overlays are already blended here.
        materials = {
            "west": self._build_surface_material("west", surfaces.west),
            "east": self._build_surface_material("east", surfaces.east),
            "south": self._build_surface_material("south", surfaces.south),
            "north": self._build_surface_material("north", surfaces.north),
            "floor": self._build_surface_material("floor", surfaces.floor),
            "ceiling": self._build_surface_material("ceiling", surfaces.ceiling),
        }

        room = pra.ShoeBox(
            p=[
                plan.room_dimensions.length_m,
                plan.room_dimensions.width_m,
                plan.room_dimensions.height_m,
            ],
            fs=config.sample_rate_hz,
            materials=materials,
            max_order=config.max_order,
            air_absorption=config.air_absorption,
        )

        room.add_source(
            [
                plan.speaker_position.x_m,
                plan.speaker_position.y_m,
                plan.speaker_position.z_m,
            ]
        )

        room.add_microphone(
            [
                plan.listener_position.x_m,
                plan.listener_position.y_m,
                plan.listener_position.z_m,
            ]
        )

        return room

    def _calculate_frequency_response(
        self,
        plan: AcousticSimulationPlan,
        config: AcousticSimulationConfig,
        log: logging.LoggerAdapter,
    ) -> tuple[np.ndarray, np.ndarray]:
        room = self._build_room(
            plan=plan,
            config=config,
        )
        room.compute_rir()

        rir = np.asarray(
            room.rir[0][0],
            dtype=float,
        )

        fft_size = max(
            config.fft_size,
            len(rir),
        )

        log.info(
            "acoustic_simulation_completed "
            "rir_length=%s fft_size=%s config_fft_size=%s max_order=%s",
            len(rir),
            fft_size,
            config.fft_size,
            config.max_order,
        )

        room_fft = np.fft.rfft(
            rir,
            n=fft_size,
        )

        # Room simulation: approximate how the listener hears the source by
        # applying the full-RIR magnitude spectrum. ffmpeg's volume filter
        # works in amplitude dB, so use 20*log10(|H|), not power dB.
        gain_db = 20.0 * np.log10(
            np.abs(room_fft) + EPSILON
        )

        frequencies = np.fft.rfftfreq(
            fft_size,
            d=1.0 / config.sample_rate_hz,
        )

        # Centre around 0 dB so band gains express relative room coloring
        # (bass boost, HF rolloff, modes) without uniformly boosting loudness.
        broadband_mask = (frequencies >= 20) & (frequencies <= 15_000)
        if broadband_mask.any():
            gain_db -= float(np.mean(gain_db[broadband_mask]))

        return frequencies, gain_db

    def _aggregate_bands(
        self,
        frequencies: np.ndarray,
        gain_db: np.ndarray,
        config: AcousticSimulationConfig,
    ) -> list[FrequencyBandResult]:
        results: list[FrequencyBandResult] = []

        for band in FREQUENCY_BANDS:
            mask = (
                (frequencies > 0)
                & (
                    frequencies
                    >= band.min_hz
                )
                & (
                    frequencies
                    < band.max_hz
                )
            )

            band_values = gain_db[mask]

            if len(band_values) == 0:
                band_gain_db = 0.0
            else:
                band_gain_db = float(
                    np.mean(band_values)
                )

            band_gain_db = float(
                np.clip(
                    band_gain_db,
                    config.min_gain_db,
                    config.max_gain_db,
                )
            )

            results.append(
                FrequencyBandResult(
                    min_hz=band.min_hz,
                    max_hz=band.max_hz,
                    gain_db=round(
                        band_gain_db,
                        2,
                    ),
                )
            )

        return results
