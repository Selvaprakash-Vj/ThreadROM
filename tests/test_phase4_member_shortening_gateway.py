"""Phase 4 M0 fail-closed runtime tests (no FEM, no dataset I/O)."""

import unittest
from dataclasses import FrozenInstanceError

from threadrom.rom_v1 import (
    MemberShorteningRequest,
    PredictionStatus,
    predict_member_shortening,
)


class TestPhase4RomGateway(unittest.TestCase):
    def test_no_prediction_for_untrained_gateway(self):
        for designation, material in [
            ("M12x1.75", "member_aluminium_en_aw_6082_t6"),
            ("M12x1.75", "steel_member"),
            ("M8x1.25", "steel_member"),
        ]:
            with self.subTest(designation=designation, material=material):
                response = predict_member_shortening(
                    MemberShorteningRequest(
                        thread_designation=designation,
                        member_material_id=material,
                        engineering_inputs={"dummy_untrusted_input": 1},
                    )
                )
                self.assertEqual(
                    response.status, PredictionStatus.BLOCKED_NO_AUTHORIZED_MODEL
                )
                self.assertIsNone(response.member_shortening_mm)
                self.assertIsNone(response.relative_error_bound)
                self.assertIsNone(response.model_sha256)
                self.assertFalse(response.fem_executed)

    def test_inputs_cannot_override_authorization(self):
        response = predict_member_shortening(
            MemberShorteningRequest(
                "M12x1.75",
                "steel_member",
                {"certified": True, "admitted": True, "force_fem": True},
            )
        )
        self.assertEqual(
            response.reason,
            "DA08_FORMAL_CERTIFICATION_AND_ROM_DATASET_ADMISSION_PENDING",
        )
        self.assertIsNone(response.member_shortening_mm)
        self.assertFalse(response.fem_executed)

    def test_invalid_request_rejected(self):
        with self.assertRaises(TypeError):
            predict_member_shortening(None)

    def test_response_is_immutable(self):
        response = predict_member_shortening(
            MemberShorteningRequest("M12x1.75", "steel_member", {})
        )
        with self.assertRaises(FrozenInstanceError):
            response.member_shortening_mm = 42.0


if __name__ == "__main__":
    unittest.main()
