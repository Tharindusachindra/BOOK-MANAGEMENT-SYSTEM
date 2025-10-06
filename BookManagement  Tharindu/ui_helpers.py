try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress
    RICH_AVAILABLE = True
except Exception:
    RICH_AVAILABLE = False


class RichCLI:
    """Optional Rich-based CLI UI. If Rich isn't installed, code should fall back."""

    def __init__(self):
        if not RICH_AVAILABLE:
            raise RuntimeError("Rich is not available")
        self.console = Console()

    def print_step(self, step, total_sales, books_sold, avg_satisfaction, messages, top_book=None):
        table = Table.grid(expand=True)
        table.add_column(justify="left")
        table.add_column(justify="center")
        table.add_column(justify="right")
        table.add_row(f"Step: {step}", f"Sales: ${total_sales:.2f}", f"Books Sold: {books_sold}")
        table.add_row(f"Avg Sat: {avg_satisfaction:.2f}", f"Messages: {messages}", f"Top: {top_book or 'N/A'}")
        self.console.print(Panel(table, title="Simulation Step", expand=True))

    def print_summary(self, summary):
        sim = summary.get('simulation_info', {})
        fin = summary.get('financial_metrics', {})
        cust = summary.get('customer_metrics', {})
        inv = summary.get('inventory_metrics', {})
        comm = summary.get('communication_metrics', {})

        t = Table(title="Simulation Summary", expand=True)
        t.add_column("Metric")
        t.add_column("Value")

        t.add_row("Steps completed", str(sim.get('steps_completed', 0)))
        t.add_row("Total Sales", f"${fin.get('total_sales', 0):.2f}")
        t.add_row("Books Sold", str(fin.get('total_books_sold', 0)))
        t.add_row("Avg Satisfaction", f"{cust.get('average_satisfaction', 0):.2f}")
        t.add_row("Stock Remaining", str(inv.get('total_stock_remaining', 0)))
        t.add_row("Total Messages", str(comm.get('total_messages', 0)))

        self.console.print(t)
