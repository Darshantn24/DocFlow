from typing import Generic, TypeVar

from pydantic import BaseModel, Field, ConfigDict, model_validator

from docflow.enums import FieldStatus, Provenance


T = TypeVar("T")


class FieldMetadata(BaseModel, Generic[T]):

    model_config = ConfigDict(extra="forbid")

    # Field values
    value: T | None = None
    raw_text: str | None = None
    evidence_text: str | None = None
    candidate: T | None = None

    # Extraction information
    status: FieldStatus
    provenance: Provenance

    # Confidence
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0
    )

    # Evidence information
    source_location: str | None = None
    location_note: str | None = None
    inference_basis: str | None = None

    @model_validator(mode="after")
    def validate_metadata_consistency(self):

        if self.status == FieldStatus.ABSENT and self.value is not None:
            raise ValueError("An absent field cannot have an accepted value")

        if self.status == FieldStatus.ABSENT and self.provenance != Provenance.NONE:
            raise ValueError("An absent field must have NONE provenance")

        if self.provenance == Provenance.NONE and self.value is not None:
            raise ValueError("A field with NONE provenance cannot have an accepted value")

        if self.provenance == Provenance.INFERRED:
            if self.value is not None and not self.inference_basis:
                raise ValueError("Inferred values must include an inference basis")

        return self