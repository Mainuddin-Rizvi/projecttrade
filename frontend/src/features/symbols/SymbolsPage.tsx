import { useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useSymbolSearch, useSymbolStatus, useSymbolActions } from "@/lib/queries";

const EXCHANGES = ["ALL", "NSE", "BSE", "MCX"];

export default function SymbolsPage() {
  const [query, setQuery] = useState("");
  const [exchange, setExchange] = useState("ALL");
  const { data: results = [], isFetching } = useSymbolSearch(query, "ALL", exchange);
  const { data: status } = useSymbolStatus();
  const { refreshMaster } = useSymbolActions();

  const masterLoaded = status ? Object.values(status.files).some((f) => f.exists && f.size > 0) : false;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Symbols"
        description="Search the FYERS symbol master (NSE/BSE/MCX) for instruments to deploy."
        actions={
          <Button variant="outline" onClick={() => refreshMaster.mutate()} disabled={refreshMaster.isPending}>
            <RefreshCw className={`h-4 w-4 ${refreshMaster.isPending ? "animate-spin" : ""}`} /> Refresh master
          </Button>
        }
      />

      {!masterLoaded && (
        <Card className="border-dashed">
          <CardContent className="py-4 text-sm text-muted-foreground">
            Symbol master not downloaded yet. Click <b>Refresh master</b> to fetch the public FYERS
            symbol files (no login required).
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Search className="h-4 w-4" /> Search
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-2 sm:flex-row">
            <Select value={exchange} onValueChange={setExchange}>
              <SelectTrigger className="sm:w-32"><SelectValue /></SelectTrigger>
              <SelectContent>{EXCHANGES.map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent>
            </Select>
            <Input
              className="flex-1"
              placeholder="Type RELIANCE, NIFTY 23500 CE, CRUDEOIL…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              autoFocus
            />
          </div>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Symbol</TableHead>
                <TableHead>Name</TableHead>
                <TableHead>Exchange</TableHead>
                <TableHead>Expiry</TableHead>
                <TableHead className="text-right">Strike</TableHead>
                <TableHead>Type</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {results.map((r) => (
                <TableRow key={`${r.segment}:${r.symbol}`}>
                  <TableCell className="tabular text-xs">{r.symbol}</TableCell>
                  <TableCell className="text-xs">{r.name}</TableCell>
                  <TableCell><Badge variant="secondary">{r.exchange}</Badge></TableCell>
                  <TableCell className="text-xs">{r.expiry || "—"}</TableCell>
                  <TableCell className="text-right tabular">{r.strike ?? "—"}</TableCell>
                  <TableCell>{r.option_type || "—"}</TableCell>
                </TableRow>
              ))}
              {query.trim().length >= 2 && results.length === 0 && !isFetching && (
                <TableRow><TableCell colSpan={6} className="py-6 text-center text-muted-foreground">No matches.</TableCell></TableRow>
              )}
              {query.trim().length < 2 && (
                <TableRow><TableCell colSpan={6} className="py-6 text-center text-muted-foreground">Type at least 2 characters.</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
