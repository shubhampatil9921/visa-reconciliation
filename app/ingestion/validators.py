
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandas as pd


# Required columns for each source
REQUIRED_COLUMNS = {
    "CBS": [
        "transaction_id", "transaction_date", "posting_date",
        "account_ref", "pan_token", "auth_code", "txn_type",
        "debit_credit", "amount", "currency", "reference_id",
    ],
    "CMS": [
        "event_id", "event_date", "pan_token", "auth_code",
        "merchant_id", "txn_type", "original_ref", "amount",
        "currency", "event_status",
    ],
    "VISA": [
        "visa_id", "clearing_date", "txn_date", "pan_token",
        "auth_code", "merchant_id", "event_type", "original_ref",
        "amount", "currency",
    ],
    "TTUM_CBS": [
        "ttum_id", "posting_date", "source_case_id",
        "debit_credit", "amount", "currency",
    ],
}

# Unique identifier for each source
ID_COLUMNS = {
    "CBS": "transaction_id",
    "CMS": "event_id",
    "VISA": "visa_id",
    "TTUM_CBS": "ttum_id",
}

# Supported values based on the supplied sample and current assumptions
ALLOWED_VALUES = {
    "CBS": {
        "txn_type": {"PURCHASE", "REVERSAL"},
        "debit_credit": {"D", "C"},
    },
    "CMS": {
        "txn_type": {"AUTH", "REVERSAL"},
        "event_status": {"APPROVED"},
    },
    "VISA": {
        "event_type": {"PRESENTMENT", "REVERSAL"},
    },
    "TTUM_CBS": {
        "debit_credit": {"D", "C"},
    },
}

DATE_COLUMNS = {
    "CBS": ["transaction_date", "posting_date"],
    "CMS": ["event_date"],
    "VISA": ["clearing_date", "txn_date"],
    "TTUM_CBS": ["posting_date"],
}

# These fields must contain a value in every row.
# Reference fields are deliberately optional.
NON_EMPTY_COLUMNS = {
    "CBS": [
        "transaction_id", "transaction_date", "posting_date",
        "account_ref", "pan_token", "auth_code", "txn_type",
        "debit_credit", "amount", "currency",
    ],
    "CMS": [
        "event_id", "event_date", "pan_token", "auth_code",
        "merchant_id", "txn_type", "amount", "currency",
        "event_status",
    ],
    "VISA": [
        "visa_id", "clearing_date", "txn_date", "pan_token",
        "auth_code", "merchant_id", "event_type", "amount",
        "currency",
    ],
    "TTUM_CBS": [
        "ttum_id", "posting_date", "source_case_id",
        "debit_credit", "amount", "currency",
    ],
}


def add_error(errors, source, row_id, field, code, message):
    """Add one validation error to the error collection."""
    errors.append({
        "source": source,
        "row_id": row_id,
        "field": field,
        "error_code": code,
        "message": message,
    })


def validate_date(value):
    """Accept dates strictly in YYYY-MM-DD format."""
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def validate_amount(value, allow_negative):
    """Check that an amount is a valid finite decimal."""
    try:
        amount = Decimal(value)
    except InvalidOperation:
        return False

    if not amount.is_finite():
        return False

    if not allow_negative and amount < 0:
        return False

    return True


def validate_source(source, df):
    """
    Validate one source DataFrame.

    Returns:
        valid_df: rows with no validation errors
        rejected_df: rows with one or more validation errors
        errors_df: detailed validation errors
    """
    errors = []
    rejected_row_indexes = set()

    required_columns = REQUIRED_COLUMNS[source]
    id_column = ID_COLUMNS[source]

    # Check required columns before validating individual rows.
    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        for column in missing_columns:
            add_error(
                errors,
                source,
                "FILE",
                column,
                "MISSING_COLUMN",
                f"Required column '{column}' is missing.",
            )

        errors_df = pd.DataFrame(errors)
        return df.iloc[0:0].copy(), df.copy(), errors_df

    # Work on a copy; never modify the original DataFrame.
    df = df.copy()

    # Check each record.
    for index, row in df.iterrows():
        row_id = row[id_column].strip() or f"ROW_{index + 2}"

        # Required/non-empty fields
        for column in NON_EMPTY_COLUMNS[source]:
            if not row[column].strip():
                add_error(
                    errors, source, row_id, column,
                    "EMPTY_VALUE",
                    f"'{column}' cannot be empty.",
                )
                rejected_row_indexes.add(index)

        # Date validation
        for column in DATE_COLUMNS[source]:
            value = row[column].strip()

            if value and not validate_date(value):
                add_error(
                    errors, source, row_id, column,
                    "INVALID_DATE",
                    "Date must use YYYY-MM-DD format and be valid.",
                )
                rejected_row_indexes.add(index)

        # Amount validation:
        # CBS may contain signed ledger amounts.
        # Other sources must contain non-negative magnitudes.
        allow_negative = source == "CBS"

        if not validate_amount(row["amount"].strip(), allow_negative):
            print(validate_amount(row["amount"].strip(), allow_negative),row["amount"].strip() )
            add_error(
                errors, source, row_id, "amount",
                "INVALID_AMOUNT",
                "Amount must be a valid finite decimal"
                + ("." if allow_negative else " greater than or equal to zero."),
            )
            rejected_row_indexes.add(index)

        # Currency validation
        currency = row["currency"].strip()

        if not re.fullmatch(r"[A-Z]{3}", currency):
            add_error(
                errors, source, row_id, "currency",
                "INVALID_CURRENCY",
                "Currency must be a three-letter uppercase code.",
            )
            rejected_row_indexes.add(index)

        # Allowed categorical values
        for column, allowed in ALLOWED_VALUES.get(source, {}).items():
            value = row[column].strip()

            if value and value not in allowed:
                add_error(
                    errors, source, row_id, column,
                    "INVALID_CATEGORY",
                    f"Unsupported value '{value}'. "
                    f"Currently supported values: {sorted(allowed)}",
                )
                rejected_row_indexes.add(index)

    # A source ID must be unique.
    duplicate_mask = df[id_column].duplicated(keep=False)

    for index in df.index[duplicate_mask]:
        row_id = df.at[index, id_column]

        add_error(
            errors, source, row_id, id_column,
            "DUPLICATE_SOURCE_ID",
            f"Duplicate source identifier '{row_id}'.",
        )
        rejected_row_indexes.add(index)

    rejected_df = df.loc[
        df.index.isin(rejected_row_indexes)
    ].copy()

    valid_df = df.loc[
        ~df.index.isin(rejected_row_indexes)
    ].copy()

    errors_df = pd.DataFrame(errors, columns=[
        "source", "row_id", "field", "error_code", "message"
    ])

    return valid_df, rejected_df, errors_df
