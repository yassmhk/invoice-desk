export function formatAmount(amount: string, currency: string): string {
  // The typed text goes in as is: Intl accepts decimal strings without rounding them.
  return new Intl.NumberFormat("en-GB", { style: "currency", currency }).format(
    amount as Intl.StringNumericLiteral,
  );
}

export function formatDate(iso: string): string {
  // Midnight UTC shown in UTC, or the day could change with the reader's time zone.
  return new Date(iso).toLocaleDateString("en-GB", { dateStyle: "medium", timeZone: "UTC" });
}
