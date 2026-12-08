# Lista de la compra de la semana, con lo que cuesta cada cosa

precios = {"pan": 1.20, "leche": 0.95, "huevos": 2.40, "tomates": 1.80, "café": 4.50}
compras = [("pan", 2), ("leche", 3), ("huevos", 1), ("café", 1)]
presupuesto = 15


definir total_de(compras):
    total = 0
    por artículo, cantidad en compras:
        total = total + precios[artículo] * cantidad
    devolver redondear(total, 2)


por artículo, cantidad en compras:
    imprimir(f"{cantidad} x {artículo}: {precios[artículo] * cantidad:.2f}")

gasto = total_de(compras)
imprimir(f"Total: {gasto:.2f}")
si gasto > presupuesto:
    imprimir(f"Te pasas por {gasto - presupuesto:.2f}. Quita algo de la lista.")
sino:
    imprimir(f"Te sobran {presupuesto - gasto:.2f}. Cabe en el presupuesto.")
