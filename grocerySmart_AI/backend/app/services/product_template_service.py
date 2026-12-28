from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


def generate_product_template():
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Products"

    headers = [
        "name",
        "sku",
        "barcode",
        "category_id",
        "description",
        "cost_price",
        "selling_price",
        "tax_percentage",
        "stock_quantity",
        "reorder_level",
        "unit"
    ]

    worksheet.append(headers)

    # Sample rows
    sample_rows = [
        [
            "Premium Basmati Rice",
            "RICE001",
            "8901234567890",
            1,
            "Premium quality rice",
            50,
            65,
            5,
            100,
            10,
            "kg"
        ],
        [
            "Sunflower Oil",
            "OIL001",
            "8901234567891",
            2,
            "Refined sunflower oil",
            100,
            125,
            5,
            50,
            10,
            "liter"
        ]
    ]

    for row in sample_rows:
        worksheet.append(row)

    # Format header
    for cell in worksheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(
            start_color="2563EB",
            end_color="2563EB",
            fill_type="solid"
        )
        cell.alignment = Alignment(horizontal="center")

    # Set column widths
    for column in worksheet.columns:
        column_letter = get_column_letter(column[0].column)
        max_length = max(
            len(str(cell.value or ""))
            for cell in column
        )
        worksheet.column_dimensions[column_letter].width = max_length + 4

    # Freeze header
    worksheet.freeze_panes = "A2"

    output = BytesIO()
    workbook.save(output)
    output.seek(0)

    return output