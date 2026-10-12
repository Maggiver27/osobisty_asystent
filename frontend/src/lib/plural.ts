import type { Lang } from "./format";

/** Polska odmiana: 1 priorytet, 2 priorytety, 5 priorytetów. forms = [jeden, kilka, wiele]. */
export function plural(lang: Lang, n: number, forms: [string, string, string]): string {
  if (lang !== "pl") return n === 1 ? forms[0] : forms[1];
  const rule = new Intl.PluralRules("pl-PL").select(n);
  return rule === "one" ? forms[0] : rule === "few" ? forms[1] : forms[2];
}
