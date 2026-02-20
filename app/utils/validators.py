"""Validadores reutilizáveis para CPF/CNPJ."""


def validar_cpf(cpf: str) -> bool:
    """Valida CPF com cálculo dos dígitos verificadores."""
    digits = [int(c) for c in cpf if c.isdigit()]
    if len(digits) != 11 or len(set(digits)) == 1:
        return False

    for i in range(9, 11):
        total = sum(d * ((i + 1) - idx) for idx, d in enumerate(digits[:i]))
        remainder = total % 11
        expected = 0 if remainder < 2 else 11 - remainder
        if digits[i] != expected:
            return False
    return True


def validar_cnpj(cnpj: str) -> bool:
    """Valida CNPJ com cálculo dos dígitos verificadores."""
    digits = [int(c) for c in cnpj if c.isdigit()]
    if len(digits) != 14 or len(set(digits)) == 1:
        return False

    weights_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    weights_2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    total = sum(d * w for d, w in zip(digits[:12], weights_1))
    remainder = total % 11
    expected = 0 if remainder < 2 else 11 - remainder
    if digits[12] != expected:
        return False

    total = sum(d * w for d, w in zip(digits[:13], weights_2))
    remainder = total % 11
    expected = 0 if remainder < 2 else 11 - remainder
    if digits[13] != expected:
        return False

    return True


def formatar_cpf(cpf: str) -> str:
    d = "".join(c for c in cpf if c.isdigit())
    return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"


def formatar_cnpj(cnpj: str) -> str:
    d = "".join(c for c in cnpj if c.isdigit())
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"
