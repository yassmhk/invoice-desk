import { expect, test } from "vitest";
import { errorMessage } from "./api";
import { fromForm, normalizeAmount, toForm } from "./form";

test.each([
  ["1.234,56 €", "1234.56"],
  ["1,234.56", "1234.56"],
  ["605,00", "605.00"],
  ["-12.5", "-12.5"],
  ["100", "100"],
  ["", ""],
])("normalizeAmount(%j)", (typed, expected) => {
  expect(normalizeAmount(typed)).toBe(expected);
});

test("empty fields go back to the server as null", () => {
  const data = {
    supplier_name: null,
    supplier_tax_id: "B12345674",
    customer_tax_id: null,
    invoice_number: "7",
    issue_date: "2026-03-05",
    due_date: null,
    currency: "EUR",
    tax_lines: [{ rate: "21.00", base: "100.00", amount: "21.00" }],
    withholding: "0.00",
    total: null,
  };
  expect(fromForm(toForm(data))).toEqual(data);
});

test("validation problems name the field", () => {
  const detail = [{ loc: ["body", "tax_lines", 0, "base"], msg: "Input should be a number" }];
  expect(errorMessage(detail)).toBe("tax lines 0 base: Input should be a number");
  expect(errorMessage("Not allowed.")).toBe("Not allowed.");
  expect(errorMessage(undefined)).toBe("Something went wrong. Try again.");
});
