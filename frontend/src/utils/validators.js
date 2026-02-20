export function validateCpfCnpj(value) {
  const digits = value.replace(/\D/g, "");
  if (digits.length === 11) return validateCpf(digits);
  if (digits.length === 14) return validateCnpj(digits);
  return false;
}

function validateCpf(d) {
  if (new Set(d).size === 1) return false;
  const digits = [...d].map(Number);

  for (let i = 9; i <= 10; i++) {
    let sum = 0;
    for (let j = 0; j < i; j++) {
      sum += digits[j] * (i + 1 - j);
    }
    const rem = sum % 11;
    const expected = rem < 2 ? 0 : 11 - rem;
    if (digits[i] !== expected) return false;
  }
  return true;
}

function validateCnpj(d) {
  if (new Set(d).size === 1) return false;
  const digits = [...d].map(Number);

  const w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  const w2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];

  let sum = w1.reduce((acc, w, i) => acc + digits[i] * w, 0);
  let rem = sum % 11;
  if (digits[12] !== (rem < 2 ? 0 : 11 - rem)) return false;

  sum = w2.reduce((acc, w, i) => acc + digits[i] * w, 0);
  rem = sum % 11;
  if (digits[13] !== (rem < 2 ? 0 : 11 - rem)) return false;

  return true;
}
