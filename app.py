import dash
from dash import dcc, html, Input, Output, State
import plotly.express as px
import pandas as pd
import numpy as np
from scipy import stats

# Load and preprocess data
df = pd.read_csv('data/index_1.csv')
df['datetime'] = pd.to_datetime(df['datetime'])
df['date'] = pd.to_datetime(df['date'])

UAH_TO_CZK = 0.48
df['money'] = df['money'] * UAH_TO_CZK
df['hour'] = df['datetime'].dt.hour
df['day_of_week'] = df['datetime'].dt.day_name()
df['week'] = df['datetime'].dt.isocalendar().week
df['year'] = df['datetime'].dt.year
df['iso_year'] = df['datetime'].dt.isocalendar().year
df['year_week'] = df['iso_year'].astype(str) + '-W' + df['week'].astype(str).str.zfill(2)
df['month'] = df['datetime'].dt.month
df['month_name'] = df['datetime'].dt.strftime('%B')

coffee_types = sorted(df['coffee_name'].unique())

# week start and end dates
week_dates = df.groupby('year_week').agg({
    'date': ['min', 'max']
}).reset_index()
week_dates.columns = ['year_week', 'week_start', 'week_end']

COLORS = {
    'Americano': '#1f77b4',  # blue
    'Americano with Milk': '#aec7e8',  # light blue
    'Latte': '#ff7f0e',  # orange
    'Cappuccino': '#ffbb78',  # light orange
    'Espresso': '#2ca02c',  # green (safe when not paired with red)
    'Cortado': '#98df8a',  # light green
    'Hot Chocolate': '#d62728',  # red
    'Cocoa': '#ff9896',  # light red
}

# Dash init
app = dash.Dash(__name__)
server = app.server
app.title = "Coffee Sales Visualization"

#*******APP LAYOUT**************
app.layout = html.Div(
    style={'padding': 20, 
        'fontFamily': 'Arial, sans-serif'
    },
    children=[
        html.H1("Coffee Sales in a Vending Machine Visualization", 
                style={'textAlign': 'center', 'marginBottom': 10}),
        
        # Filters
        html.Div([
            # Coffee Type
            html.Div([
                html.H3("Coffee Type:", style={'marginBottom': 10}),
                dcc.RadioItems([coffee for coffee in coffee_types] + ['All'],
                    'All',
                    id='coffee-type-filter',
                    labelStyle={'display': 'block', 'marginBottom': 5})
            ], style={'width': '20%', 'display': 'inline-block', 'verticalAlign': 'top', 'marginRight': 50}),
            
            # Day of Week
            html.Div([
                html.H3("Days of Week:", style={'marginBottom': 10}),
                dcc.Checklist(
                    id='day-filter',
                    options=[
                        {'label': 'MON', 'value': 'Monday'},
                        {'label': 'TUE', 'value': 'Tuesday'},
                        {'label': 'WED', 'value': 'Wednesday'},
                        {'label': 'THU', 'value': 'Thursday'},
                        {'label': 'FRI', 'value': 'Friday'},
                        {'label': 'SAT', 'value': 'Saturday'},
                        {'label': 'SUN', 'value': 'Sunday'}
                    ],
                    value=['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
                    labelStyle={'display': 'block', 'marginBottom': 5}
                )
            ], style={'width': '20%', 'display': 'inline-block', 'verticalAlign': 'top'})
        ], style={'marginBottom': 30, 'padding': 20, 'backgroundColor': '#f9f9f9', 'borderRadius': 5}),
        
        # selected week
        dcc.Store(id='selected-week', data=None),
        
        # Heatmap
        html.Div([
            html.H2("Sales Heatmap: Coffee Types vs Weeks", style={'textAlign': 'center'}),
            html.P("Click on a week column to filter all charts by that week. Click the same week again to deselect.",
                style={'textAlign': 'center', 'color': '#666'}),
            dcc.Graph(id='heatmap-graph')
        ], style={'marginBottom': 40}),
        
        # Bump/Bar Chart and Scatter Plot
        html.Div([
            html.Div([
                html.H2("Revenue Ranking / Monthly Revenue", style={'textAlign': 'center'}),
                dcc.Graph(id='bump-chart')
            ], style={'width': '48%', 'display': 'inline-block', 'verticalAlign': 'top'}),
            
            html.Div([
                html.H2("Price vs Quantity Correlation", style={'textAlign': 'center'}),
                dcc.Graph(id='scatter-graph')
            ], style={'width': '48%', 'display': 'inline-block', 'verticalAlign': 'top', 'marginLeft': '4%'})
        ], style={'marginBottom': 40}),
        
        # Line Chart
        html.Div([
            html.H2("Sales Trends Throughout the Day", style={'textAlign': 'center'}),
            dcc.Graph(id='line-graph')
        ])
    ]
)


#**************FUNCTIONS*****************************
def filter_data(df, coffee_type, days, selected_week=None):
    filtered = df.copy()
    if days is not None and len(days) == 0:
        return filtered.iloc[0:0]
    if coffee_type != 'All':
        filtered = filtered[filtered['coffee_name'] == coffee_type]
    if days:
        filtered = filtered[filtered['day_of_week'].isin(days)]
    if selected_week:
        filtered = filtered[filtered['year_week'] == selected_week]
    
    return filtered


def get_heatmap(filtered, coffee_type, days, selected_week, week_dates):
    heatmap_data = (filtered
                    .groupby(['coffee_name', 'year_week'])
                    .size()
                    .reset_index(name='quantity'))
    pivot = heatmap_data.pivot(index='coffee_name', columns='year_week', values='quantity').fillna(0)
    hover_text = [
    [
        f"{coffee}"
        f"<br>Week: {week}"
        f"<br>{week_dates.loc[week_dates['year_week'] == week, 'week_start'].iloc[0].strftime('%Y-%m-%d')} "
        f"to {week_dates.loc[week_dates['year_week'] == week, 'week_end'].iloc[0].strftime('%Y-%m-%d')}"
        f"<br>Quantity: {pivot.loc[coffee, week]:.0f}"
        for week in pivot.columns
    ]
    for coffee in pivot.index
]

    fig = px.imshow(pivot,
                    title="Coffee Sales Heatmap by Week",
                    height=500,
                    labels={'x':'Week', 'y':'Coffee Type', 'color':'Quantity Sold'},
                    aspect='auto',
                    color_continuous_scale='Blues')
    fig.update_traces(hovertext=hover_text, hovertemplate='%{hovertext}')

    # selected week line
    if selected_week and selected_week in pivot.columns:
        fig.add_vline(x=list(pivot.columns).index(selected_week),
                      line_color='red',
                      line_width=2)
    return fig


def get_bump_chart(filtered, coffee_types, colors):
    monthly_revenue = (filtered.groupby(['month', 'month_name', 'coffee_name'], as_index=False)['money'].sum()
        .sort_values(['month', 'money'], ascending=[True, False]))
    monthly_revenue['rank'] = monthly_revenue.groupby('month')['money'].rank(ascending=False, method='first')
    fig = px.line(monthly_revenue,
                  x='month_name',
                  y='rank',
                  title="Coffee Type Revenue Ranking by Month (1 = Highest Revenue)",
                  color='coffee_name',
                  markers=True,
                  labels={'month_name': 'Month', 'rank': 'Rank', 'coffee_name': ''},
                  color_discrete_map=colors,
                  height=400,
                  hover_name='coffee_name',
                  hover_data={'month_name': True, 'rank': ':.2f', 'coffee_name': False})
    fig.update_yaxes(autorange="reversed") # rank 1 on top
    return fig


def get_bar_chart(filtered, coffee_type, colors):
    monthly_revenue = (filtered.groupby(['month', 'month_name'], as_index=False)['money'].sum()
        .sort_values('month'))
    fig = px.bar(monthly_revenue,
                 x='month_name',
                 y='money',
                 title=f"Monthly Revenue: {coffee_type}",
                 labels={'month_name': 'Month', 'money': 'Total Revenue (CZK)'},
                 color_discrete_sequence=[colors.get(coffee_type, '#808080')],
                 height=400,
                 hover_data={'month_name': True, 'money': ':.2f'})
    fig.update_layout(showlegend=False)
    return fig


def get_line_chart(filtered, coffee_type):
    plot_coffees = coffee_types if coffee_type == 'All' else [coffee_type]
    hourly_avg = (filtered[filtered['coffee_name'].isin(plot_coffees)]
        .groupby(['hour', 'coffee_name'], as_index=False)
        .size())
    fig = px.line(hourly_avg,
                  x='hour',
                  y='size',
                  title="Average Sales by Hour of Day",
                  color='coffee_name',
                  markers=True,
                  color_discrete_map=COLORS,
                  labels={'hour': 'Hour', 'size': 'Average Quantity Sold', 'coffee_name': ''},
                  hover_name='coffee_name',
                  hover_data={'hour': True, 'size': ':.2f', 'coffee_name': False})
    fig.update_layout(height=400, xaxis=dict(range=[5.5, 22.5], dtick=2))
    return fig


def get_scatterplot(filtered):
    scatter_data = (filtered
                    .groupby('coffee_name', as_index=False)
                    .agg(unit_price=('money', 'mean'), quantity=('coffee_name', 'count')))

    # Scatter plot
    fig = px.scatter(scatter_data,
                     x='unit_price',
                     y='quantity',
                     color='coffee_name',
                     title="Unit Price vs Quantity Sold",
                     color_discrete_map=COLORS,
                     hover_name='coffee_name',
                     hover_data={'coffee_name': False, 'unit_price': ':.2f', 'quantity': True},
                     height=400,
                     labels={'coffee_name': '', 'unit_price': 'Avg Unit Price (CZK)', 'quantity': 'Quantity Sold'})
    fig.update_layout(showlegend=False)

    # Trendline
    if len(scatter_data) > 1:
        slope, intercept, r_value, *_ = stats.linregress(scatter_data['unit_price'], scatter_data['quantity'])
        scatter_data['trend'] = slope * scatter_data['unit_price'] + intercept
        fig.add_traces(
            px.line(scatter_data,
                    x='unit_price',
                    y='trend',
            ).update_traces(
                line=dict(color='rgba(0,0,0,0.4)', width=2, dash='dash'),
                hovertemplate=f"R² = {r_value**2:.3f}<extra></extra>"
            ).data)
    return fig


#*************CALLBACKS*****************************************
@app.callback(
    Output('heatmap-graph', 'figure'),
    Input('coffee-type-filter', 'value'),
    Input('day-filter', 'value'),
    Input('selected-week', 'data')
)
def update_heatmap(coffee_type, days, selected_week):
    filtered = filter_data(df, coffee_type, days)
    return get_heatmap(filtered, coffee_type, days, selected_week, week_dates)


@app.callback(
    Output('bump-chart', 'figure'),
    [Input('coffee-type-filter', 'value'),
     Input('day-filter', 'value'),
     Input('selected-week', 'data')]
)
def update_bump_chart(coffee_type, days, selected_week):
    filtered = filter_data(df, coffee_type, days, selected_week)
    if coffee_type == 'All':
        return get_bump_chart(filtered, coffee_types, COLORS)
    return get_bar_chart(filtered, coffee_type, COLORS)


@app.callback(
    Output('scatter-graph', 'figure'),
    Input('coffee-type-filter', 'value'),
    Input('day-filter', 'value'),
    Input('selected-week', 'data')
)
def update_scatterplot(coffee_type, days, selected_week):
    filtered = filter_data(df, coffee_type, days, selected_week)
    return get_scatterplot(filtered)


@app.callback(
    Output('line-graph', 'figure'),
    [Input('coffee-type-filter', 'value'),
     Input('day-filter', 'value'),
     Input('selected-week', 'data')]
)
def update_line_chart(coffee_type, days, selected_week):
    filtered = filter_data(df, coffee_type, days, selected_week)
    return get_line_chart(filtered, coffee_type)


@app.callback(
    Output('selected-week', 'data'),
    Input('heatmap-graph', 'clickData'),
    State('selected-week', 'data')
)
def update_selected_week(clickData, current_week):
    if clickData is None:
        return current_week
    clicked_week = clickData['points'][0]['x']
    if clicked_week == current_week:
        return None
    return clicked_week


if __name__ == '__main__':
    app.run_server(debug=False, port=8050)