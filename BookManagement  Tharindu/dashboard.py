import dash
from dash import dcc, html, Input, Output, State, callback_context, dash_table
import dash_bootstrap_components as dbc
import plotly.graph_objs as go
import pandas as pd
import threading
import time
import dash
from dash import dcc, html, Input, Output, State, callback_context, dash_table
import dash_bootstrap_components as dbc
import plotly.graph_objs as go
import pandas as pd
import threading
import time
import base64
from datetime import datetime
import queue

from simulation import BookstoreModel

# Modern dashboard: sidebar + tabs + DataTables + charts

SIDEBAR_STYLE = {
    "position": "fixed",
    "top": 0,
    "left": 0,
    "bottom": 0,
    "width": "260px",
    "padding": "20px",
    "background-color": "#111827",
    "color": "#e5e7eb"
}

CONTENT_STYLE = {
    "margin-left": "280px",
    "margin-right": "20px",
    "padding": "20px",
}


class BookstoreDashboard:

    def __init__(self):
        external_stylesheets = [dbc.themes.BOOTSTRAP]
        self.app = dash.Dash(__name__, external_stylesheets=external_stylesheets)
        self.model = None
        self.simulation_thread = None
        self.is_running = False
        self.simulation_queue = queue.Queue()
        self.setup_layout()
        self.setup_callbacks()

    def setup_layout(self):
        sidebar = html.Div([
            html.H2("Bookstore", style={"color": "#fff"}),
            html.Hr(),
            html.P("Simulation Controls", className="lead", style={"color": "#cbd5e1"}),

            dbc.Label("Customers", style={"color": "#cbd5e1"}),
            dbc.Input(id='num-customers', type='number', value=10, min=1, max=200),
            html.Br(),
            dbc.Label("Employees", style={"color": "#cbd5e1"}),
            dbc.Input(id='num-employees', type='number', value=3, min=1, max=50),
            html.Br(),
            dbc.Label("Steps", style={"color": "#cbd5e1"}),
            dbc.Input(id='sim-steps', type='number', value=200, min=10, max=5000),
            html.Br(),
            dbc.Button("Start", id='start-btn', color='success', className='me-2'),
            dbc.Button("Pause", id='pause-btn', color='warning', className='me-2'),
            dbc.Button("Stop", id='stop-btn', color='danger'),
            html.Br(), html.Br(),
            dbc.Button("Reset", id='reset-btn', color='secondary'),
            html.Hr(),
            html.P("Auto refresh:" , style={"color": "#cbd5e1"}),
            dbc.Switch(id='auto-refresh', value=True),
            html.Hr(),
            # Export removed — reporting/export handled externally
        ], style=SIDEBAR_STYLE)

        content = html.Div([
            dbc.Container([
                dbc.Row([
                    dbc.Col(html.H1("📚 Bookstore Simulation Dashboard"), width=8),
                    dbc.Col(html.Div(id='dashboard-status', children='Ready'), width=4)
                ]),
                dbc.Tabs([
                    dbc.Tab(label='Overview', tab_id='tab-overview'),
                    dbc.Tab(label='Inventory', tab_id='tab-inventory'),
                    dbc.Tab(label='Customers', tab_id='tab-customers'),
                    dbc.Tab(label='Messages', tab_id='tab-messages'),
                    dbc.Tab(label='Summary', tab_id='tab-summary')
                ], id='tabs', active_tab='tab-overview'),
                html.Div(id='tab-content')
            ], fluid=True)
        ], style=CONTENT_STYLE)

        self.app.layout = html.Div([sidebar, content, dcc.Interval(id='interval', interval=2000, n_intervals=0)])

    def setup_callbacks(self):

        @self.app.callback(
            Output('dashboard-status', 'children'),
            [Input('start-btn', 'n_clicks'), Input('pause-btn', 'n_clicks'), Input('stop-btn', 'n_clicks'), Input('reset-btn', 'n_clicks')],
            [State('num-customers', 'value'), State('num-employees', 'value'), State('sim-steps', 'value')]
        )
        def control_sim(start, pause, stop, reset, customers, employees, steps):
            ctx = callback_context
            if not ctx.triggered:
                return 'Ready'
            button = ctx.triggered[0]['prop_id'].split('.')[0]
            if button == 'start-btn':
                if not self.is_running:
                    self.start_simulation(customers, employees, steps)
                    return 'Running'
                return 'Already running'
            if button == 'pause-btn':
                if self.is_running:
                    self.pause_simulation()
                    return 'Paused'
                return 'Not running'
            if button == 'stop-btn':
                if self.is_running:
                    self.stop_simulation()
                    return 'Stopped'
                return 'Not running'
            if button == 'reset-btn':
                self.reset_simulation()
                return 'Reset'
            return 'Ready'

        @self.app.callback(
            Output('tab-content', 'children'),
            [Input('tabs', 'active_tab'), Input('interval', 'n_intervals'), Input('auto-refresh', 'value')]
        )
        def render_tab(tab, n_intervals, auto_refresh):
            if not self.model:
                return html.Div([html.P('No simulation running')])

            summary = self.model.get_simulation_summary()

            if tab == 'tab-overview':
                # Executive summary (human-readable)
                exec_summary = self._create_executive_summary(summary)

                # KPIs and charts
                kpis = dbc.Row([
                    dbc.Col(dbc.Card(dbc.CardBody([html.H5(f"${summary['financial_metrics']['total_sales']:.2f}"), html.P('Total Sales')])), width=3),
                    dbc.Col(dbc.Card(dbc.CardBody([html.H5(str(summary['financial_metrics']['total_books_sold'])), html.P('Books Sold')])), width=3),
                    dbc.Col(dbc.Card(dbc.CardBody([html.H5(f"{summary['customer_metrics']['average_satisfaction']:.2f}"), html.P('Avg Satisfaction')])), width=3),
                    dbc.Col(dbc.Card(dbc.CardBody([html.H5(str(summary['communication_metrics']['total_messages'])), html.P('Messages')])), width=3)
                ])

                # Sales over time chart from datacollector if available
                if hasattr(self.model, 'datacollector'):
                    df = self.model.datacollector.get_model_vars_dataframe()
                    if not df.empty:
                        fig = go.Figure()
                        if 'Total Sales' in df.columns:
                            fig.add_trace(go.Scatter(x=df.index, y=df['Total Sales'], mode='lines+markers', name='Total Sales'))
                        else:
                            fig.add_trace(go.Scatter(x=df.index, y=[0]*len(df), mode='lines', name='Sales'))
                    else:
                        fig = go.Figure()
                else:
                    fig = go.Figure()

                return html.Div([
                    exec_summary,
                    kpis,
                    dbc.Row([
                        dbc.Col(dcc.Graph(figure=fig), width=8),
                        dbc.Col(dbc.Card(dbc.CardBody([html.H5('Simulation Info'), html.P(f"Steps: {summary['simulation_info']['steps_completed']}"), html.P(f"Time: {summary['simulation_info']['simulation_time_seconds']:.2f}s")])) , width=4)
                    ])
                ])

            if tab == 'tab-inventory':
                books = summary['inventory_metrics']['book_details']
                if not books:
                    return html.Div([html.P('No book data')])
                df = pd.DataFrame(books)
                # Ensure columns exist
                for col in ['title','author','price','current_stock','popularity_score']:
                    if col not in df.columns:
                        df[col] = ''

                table = dash_table.DataTable(
                    id='inventory-table',
                    columns=[{"name": i, "id": i} for i in df.columns],
                    data=df.to_dict('records'),
                    page_size=10,
                    sort_action='native',
                    filter_action='native',
                    row_selectable='single'
                )
                return html.Div([html.H4('Inventory'), table])

            if tab == 'tab-customers':
                customers = summary['customer_metrics']['customer_details']
                if not customers:
                    return html.Div([html.P('No customer data')])
                df = pd.DataFrame(customers)
                for col in ['name','budget','total_spent','books_purchased','satisfaction']:
                    if col not in df.columns:
                        df[col] = ''
                table = dash_table.DataTable(
                    id='customers-table',
                    columns=[{"name": i, "id": i} for i in df.columns],
                    data=df.to_dict('records'),
                    page_size=10,
                    sort_action='native',
                    filter_action='native',
                    row_selectable='single'
                )
                return html.Div([html.H4('Customers'), table])

            if tab == 'tab-messages':
                logs = self.model.message_bus.get_message_history(limit=50)
                if not logs:
                    return html.Div([html.P('No messages yet')])
                items = []
                for msg in logs[::-1]:
                    ts = datetime.fromtimestamp(msg.timestamp).strftime('%Y-%m-%d %H:%M:%S')
                    items.append(html.Div([html.Small(ts), html.P(f"{msg.sender_id} -> {msg.recipient_id}: {msg.message_type.value}")], style={'border-bottom': '1px solid #e5e7eb', 'padding': '6px'}))
                return html.Div(items)

            if tab == 'tab-summary':
                # Show the verbose summary in a pre block
                return html.Pre(str(summary), style={'whiteSpace': 'pre-wrap'})

            return html.Div([html.P('Unknown tab')])

        # Export removed — no callbacks for export anchors

    def start_simulation(self, num_customers, num_employees, steps):
        def run():
            try:
                self.model = BookstoreModel(num_customers, num_employees, random_seed=42)
                self.is_running = True
                for _ in range(steps):
                    if not self.is_running:
                        break
                    self.model.step()
                    time.sleep(0.05)
                self.is_running = False
            except Exception as e:
                print(f"Simulation error: {e}")
                self.is_running = False

        if not self.is_running:
            self.simulation_thread = threading.Thread(target=run)
            self.simulation_thread.daemon = True
            self.simulation_thread.start()

    def pause_simulation(self):
        self.is_running = False

    def stop_simulation(self):
        self.is_running = False
        if self.model:
            self.model.cleanup()

    def reset_simulation(self):
        self.stop_simulation()
        self.model = None

    def run_server(self, debug=True, port=8050):
        print(f"Starting dashboard on http://localhost:{port}")
        self.app.run_server(debug=debug, port=port, host='0.0.0.0')

    def _create_executive_summary(self, summary):
        # Build a short human readable executive summary and quick recommendations
        sim = summary.get('simulation_info', {})
        fin = summary.get('financial_metrics', {})
        cust = summary.get('customer_metrics', {})
        inv = summary.get('inventory_metrics', {})
        comm = summary.get('communication_metrics', {})

        lines = []
        lines.append(f"Steps: {sim.get('steps_completed', 0)} — Status: {sim.get('simulation_status', 'unknown')}")
        lines.append(f"Total sales ${fin.get('total_sales', 0):.2f} across {fin.get('total_books_sold', 0)} books")
        lines.append(f"Avg customer satisfaction: {cust.get('average_satisfaction', 0):.2f}")
        lines.append(f"Messages exchanged: {comm.get('total_messages', 0)}")

        # Recommendations
        recs = []
        # Low stock recommendation
        low_stock = [b for b in inv.get('book_details', []) if b.get('current_stock', 0) <= 3]
        if low_stock:
            recs.append(f"Low stock on {len(low_stock)} book(s). Consider restocking top sellers.")

        # Engagement/budget recommendation
        if cust.get('average_budget_remaining', 0) < 20:
            recs.append("Customers low on budget — consider promotions or increasing budgets for tests.")

        # Stall detection
        if fin.get('total_books_sold', 0) > 0 and sim.get('steps_completed', 0) > 0:
            purchases_per_step = fin.get('total_books_sold', 0) / max(1, sim.get('steps_completed', 0))
            if purchases_per_step < 0.1:
                recs.append("Purchase rate is low — simulation appears to have plateaued.")

        if not recs:
            recs.append("System running within expected parameters.")

        # Create a card for the summary
        return dbc.Card([
            dbc.CardHeader(html.H5("Executive Summary")),
            dbc.CardBody([
                html.Ul([html.Li(line) for line in lines]),
                html.H6("Recommendations:"),
                html.Ul([html.Li(r) for r in recs])
            ])
        ], className="mb-3")


def create_dashboard():
    return BookstoreDashboard()


if __name__ == '__main__':
    dash_app = BookstoreDashboard()
    dash_app.run_server()
