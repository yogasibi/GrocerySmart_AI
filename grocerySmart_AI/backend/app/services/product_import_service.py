import csv
from io import BytesIO, StringIO

from openpyxl import load_workbook
from pydantic import ValidationError

from app.schemas.product import ProductImportRow
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import Product, Category, InventoryMovement

def parse_product_file(file_content: bytes, filename: str):
    filename = filename.lower()

    if filename.endswith(".csv"):
        content = file_content.decode("utf-8-sig")
        reader = csv.DictReader(StringIO(content))
        rows = list(reader)

    elif filename.endswith(".xlsx"):
        workbook = load_workbook(
            BytesIO(file_content),
            read_only=True,
            data_only=True
        )

        worksheet = workbook.active
        values = worksheet.iter_rows(values_only=True)

        headers = next(values, None)

        if not headers:
            raise ValueError("Excel file is empty.")

        headers = [
            str(header).strip() if header is not None else ""
            for header in headers
        ]

        rows = [
            dict(zip(headers, row))
            for row in values
        ]

        workbook.close()

    else:
        raise ValueError("Only CSV and XLSX files are supported.")

    valid_rows = []
    errors = []

    for row_number, row in enumerate(rows, start=2):
        try:
            product = ProductImportRow.model_validate(row)
            valid_rows.append({
                "row_number": row_number,
                "data": product
            })

        except ValidationError as exc:
            errors.append({
                "row": row_number,
                "errors": exc.errors(include_url=False)
            })

    return {
        "valid_rows": valid_rows,
        "errors": errors,
        "total_rows": len(rows)
    }


def import_products(
    business_id: int,
    current_user_id: int,
    valid_rows: list[ProductImportRow],
    db: Session
):
    errors = []
    products_to_create = []

    # Load existing products for this business
    existing_products = (
        db.query(Product.sku, Product.barcode)
        .filter(Product.business_id == business_id)
        .all()
    )

    existing_skus = {
        sku.strip().lower()
        for sku, barcode in existing_products
    }

    existing_barcodes = {
        barcode.strip().lower()
        for sku, barcode in existing_products
        if barcode
    }

    # Track duplicates within the uploaded file
    file_skus = set()
    file_barcodes = set()

    # Validate category IDs
    category_ids = {
        item["data"].category_id
        for item in valid_rows
    }

    valid_categories = {
        category.id
        for category in db.query(Category)
        .filter(
            Category.business_id == business_id,
            Category.is_active.is_(True),
            Category.id.in_(category_ids)
        )
        .all()
    }

    for item in valid_rows:
        row_number = item["row_number"]
        row = item["data"]

        sku = row.sku.strip()
        normalized_sku = sku.lower()

        barcode = row.barcode.strip() if row.barcode else None
        normalized_barcode = barcode.lower() if barcode else None

        row_errors = []

        if row.category_id not in valid_categories:
            row_errors.append("Invalid or inactive category")

        if normalized_sku in existing_skus:
            row_errors.append("SKU already exists")

        if normalized_sku in file_skus:
            row_errors.append("Duplicate SKU in uploaded file")

        if normalized_barcode:
            if normalized_barcode in existing_barcodes:
                row_errors.append("Barcode already exists")

            if normalized_barcode in file_barcodes:
                row_errors.append("Duplicate barcode in uploaded file")

        if row_errors:
            errors.append({
                "row": row_number,
                "errors": row_errors
            })
            continue

        file_skus.add(normalized_sku)

        if normalized_barcode:
            file_barcodes.add(normalized_barcode)

        products_to_create.append({
            "row_number": row_number,
            "data": row.model_dump(exclude={"category_id"}),
            "category_id": row.category_id,
            "sku": sku,
            "barcode": barcode
        })

    created_count = 0

    try:
        for item in products_to_create:

            data = item["data"]

            product = Product(
                business_id=business_id,
                category_id=item["category_id"],
                sku=item["sku"],
                barcode=item["barcode"],
                **{
                    key: value
                    for key, value in data.items()
                    if key not in {"sku", "barcode"}
                }
            )

            db.add(product)
            db.flush()

            if product.stock_quantity > 0:
                movement = InventoryMovement(
                    business_id=business_id,
                    product_id=product.id,
                    movement_type="opening_stock",
                    quantity_change=product.stock_quantity,
                    stock_before=Decimal("0"),
                    stock_after=product.stock_quantity,
                    reason="Opening stock from bulk import",
                    created_by=current_user_id
                )

                db.add(movement)

            created_count += 1

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "total_validated": len(valid_rows),
        "created": created_count,
        "failed": len(errors),
        "errors": errors
    }