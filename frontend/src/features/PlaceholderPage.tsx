import { Construction } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface PlaceholderPageProps {
  title: string;
  description: string;
  phase: number;
  features: string[];
}

/** Used for screens whose backend feature lands in a later phase. The feature
 *  list documents exactly what will appear here, so the roadmap is visible in-app. */
export function PlaceholderPage({ title, description, phase, features }: PlaceholderPageProps) {
  return (
    <div>
      <PageHeader
        title={title}
        description={description}
        actions={<Badge variant="muted">Lands in Phase {phase}</Badge>}
      />
      <Card>
        <CardContent className="flex flex-col items-center gap-4 py-12 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-muted">
            <Construction className="h-6 w-6 text-muted-foreground" />
          </div>
          <div>
            <p className="font-medium">This screen is part of the phased migration.</p>
            <p className="mt-1 text-sm text-muted-foreground">
              All legacy functionality is preserved and arrives in Phase {phase}.
            </p>
          </div>
          <ul className="mt-2 grid max-w-md gap-1.5 text-left text-sm text-muted-foreground">
            {features.map((f) => (
              <li key={f} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />
                {f}
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
