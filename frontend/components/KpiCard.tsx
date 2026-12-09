import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface Props {
  label: string;
  value: string | number;
  hint?: string;
}

export function KpiCard({ label, value, hint }: Props) {
  return (
    <Card className="min-h-35">
      <CardHeader className="pb-1">
        <CardTitle className="text-sm font-medium text-[var(--syn-muted)]">{label}</CardTitle>
      </CardHeader>
      <CardContent className="pt-1">
        <p className="text-3xl font-semibold tracking-tight tabular-nums">{value}</p>
        {hint ? <p className="mt-2 text-xs text-[var(--syn-muted)]">{hint}</p> : null}
      </CardContent>
    </Card>
  );
}
