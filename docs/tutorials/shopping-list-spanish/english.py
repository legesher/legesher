# Lista de la compra de la semana, con lo que cuesta cada cosa

precios = {"pan": 1.20, "leche": 0.95, "huevos": 2.40, "tomates": 1.80, "café": 4.50}
compras = [("pan", 2), ("leche", 3), ("huevos", 1), ("café", 1)]
presupuesto = 15


def total_de(compras):
    total = 0
    for artículo, cantidad in compras:
        total = total + precios[artículo] * cantidad
    return round(total, 2)


for artículo, cantidad in compras:
    print(f"{cantidad} x {artículo}: {precios[artículo] * cantidad:.2f}")

gasto = total_de(compras)
print(f"Total: {gasto:.2f}")
if gasto > presupuesto:
    print(f"Te pasas por {gasto - presupuesto:.2f}. Quita algo de la lista.")
else:
    print(f"Te sobran {presupuesto - gasto:.2f}. Cabe en el presupuesto.")
