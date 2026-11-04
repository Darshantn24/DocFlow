from enum import Enum

class DocumentType(str, Enum):
    INVOICE = "invoice"
    RECEIPT = "receipt"
    UNKNOWN = "unknown"

# Testing the implementation
if __name__ == "__main__":
    # Test all three values
    print(f"Testing INVOICE: {DocumentType('invoice') == DocumentType.INVOICE}")
    print(f"Testing RECEIPT: {DocumentType('receipt') == DocumentType.RECEIPT}")
    print(f"Testing UNKNOWN: {DocumentType('unknown') == DocumentType.UNKNOWN}")

    # Testing unsupported value (will raise ValueError)
    try:
        DocumentType("purchase_order")
    except ValueError as e:
        print(f"Caught expected error for unsupported value: {e}")



class FieldStatus(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    UNREADABLE = "unreadable"


class Provenance(str, Enum):
    EXTRACTED = "extracted"
    INFERRED = "inferred"
    NONE = "none"