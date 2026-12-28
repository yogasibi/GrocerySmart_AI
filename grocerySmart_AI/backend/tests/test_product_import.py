from io import BytesIO

from openpyxl import Workbook

from app.services.product_import_service import parse_product_file


def test_parse_csv():
    content = (
        b"name,sku,category_id,cost_price,selling_price\n"
        b"Rice,RICE001,1,50,65\n"
        b"Sugar,SUG001,1,35,45\n"
    )

    result = parse_product_file(content, "products.csv")

    assert result["total_rows"] == 2
    assert len(result["valid_rows"]) == 2
    assert len(result["errors"]) == 0


def test_parse_invalid_csv():
    content = (
        b"name,sku,category_id,cost_price,selling_price\n"
        b"Rice,,1,-50,65\n"
    )

    result = parse_product_file(content, "products.csv")

    assert result["total_rows"] == 1
    assert len(result["valid_rows"]) == 0
    assert len(result["errors"]) == 1


def test_parse_excel():
    workbook = Workbook()
    worksheet = workbook.active

    worksheet.append([
        "name", "sku", "category_id",
        "cost_price", "selling_price"
    ])
    worksheet.append(["Rice", "RICE001", 1, 50, 65])

    output = BytesIO()
    workbook.save(output)

    result = parse_product_file(
        output.getvalue(),
        "products.xlsx"
    )

    assert result["total_rows"] == 1
    assert len(result["valid_rows"]) == 1
    assert len(result["errors"]) == 0