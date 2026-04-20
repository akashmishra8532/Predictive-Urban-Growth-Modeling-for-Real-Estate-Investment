"""
Interactive geospatial dashboard for Urban Growth Predictor
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import folium
from streamlit_folium import st_folium
import yaml
import os
from datetime import datetime, timedelta
from database.connection import db_manager
from database.schema import GrowthVelocityScore, UndervaluedZone, MarketActivity
from analytics.growth_velocity import GrowthVelocityCalculator
from analytics.trend_analysis import TrendAnalyzer

# Page configuration
st.set_page_config(
    page_title="Urban Growth Predictor",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .stAlert {
        padding: 1rem;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def load_config():
    """Load configuration"""
    config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


@st.cache_data(ttl=300)
def get_growth_velocity_data(city: str, horizon_months: int):
    """Get growth velocity data for a city"""
    calculator = GrowthVelocityCalculator()
    return calculator.calculate_gvs_for_all_zones(city, horizon_months)


@st.cache_data(ttl=300)
def get_undervalued_zones(city: str, min_score: float = 50):
    """Get undervalued zones for a city"""
    analyzer = TrendAnalyzer()
    return analyzer.identify_undervalued_zones(city, min_score)


@st.cache_data(ttl=300)
def get_market_summary(city: str):
    """Get market summary for a city"""
    analyzer = TrendAnalyzer()
    return analyzer.get_market_summary(city)


def create_heat_map(gvs_data, city: str):
    """Create interactive heat map using Folium"""
    # Create base map centered on city (default coordinates)
    city_coordinates = {
        'Delhi': [28.6139, 77.2090],
        'Mumbai': [19.0760, 72.8777],
        'Bangalore': [12.9716, 77.5946],
        'Chennai': [13.0827, 80.2707],
        'Kolkata': [22.5726, 88.3639],
        'Hyderabad': [17.3850, 78.4867]
    }
    
    center = city_coordinates.get(city, [28.6139, 77.2090])
    
    m = folium.Map(
        location=center,
        zoom_start=12,
        tiles='OpenStreetMap'
    )
    
    # Add markers for each zone with GVS-based color
    for zone_data in gvs_data:
        gvs = zone_data['total_gvs']
        
        # Determine color based on GVS
        if gvs >= 75:
            color = '#00ff00'  # Green for high growth
            radius = 15
        elif gvs >= 50:
            color = '#ffff00'  # Yellow for medium growth
            radius = 10
        else:
            color = '#ff0000'  # Red for low growth
            radius = 8
        
        # Add circle marker (using approximate zone coordinates)
        # In production, you would use actual zone coordinates from database
        folium.CircleMarker(
            location=[center[0] + (hash(zone_data['zone']) % 100) / 1000, 
                     center[1] + (hash(zone_data['zone']) % 100) / 1000],
            radius=radius,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.6,
            popup=f"""
            <b>{zone_data['zone']}</b><br>
            GVS: {gvs:.2f}<br>
            Category: {zone_data['growth_category']}<br>
            Municipal Score: {zone_data['municipal_score']:.2f}<br>
            Market Activity: {zone_data['market_activity_score']:.2f}<br>
            Price Velocity: {zone_data['price_velocity_score']:.2f}<br>
            Rental Absorption: {zone_data['rental_absorption_score']:.2f}
            """
        ).add_to(m)
    
    return m


def create_gvs_chart(gvs_data):
    """Create bar chart for Growth Velocity Scores"""
    df = pd.DataFrame(gvs_data)
    df = df.sort_values('total_gvs', ascending=True)
    
    fig = px.bar(
        df,
        x='total_gvs',
        y='zone',
        orientation='h',
        color='growth_category',
        color_discrete_map={
            'high': '#00ff00',
            'medium': '#ffff00',
            'low': '#ff0000'
        },
        title='Growth Velocity Score by Zone',
        labels={'total_gvs': 'GVS (0-100)', 'zone': 'Zone'},
        height=600
    )
    
    fig.update_layout(
        xaxis_title='Growth Velocity Score',
        yaxis_title='Zone',
        showlegend=True
    )
    
    return fig


def create_component_radar_chart(zone_data):
    """Create radar chart for component scores"""
    categories = ['Municipal', 'Market Activity', 'Price Velocity', 'Rental Absorption']
    values = [
        zone_data['municipal_score'],
        zone_data['market_activity_score'],
        zone_data['price_velocity_score'],
        zone_data['rental_absorption_score']
    ]
    
    fig = go.Figure(data=go.Scatterpolar(
        r=values,
        theta=categories,
        fill='toself',
        name=zone_data['zone']
    ))
    
    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, 100]
            )
        ),
        showlegend=True,
        title=f"Component Scores - {zone_data['zone']}"
    )
    
    return fig


def create_price_trend_chart(market_summary):
    """Create price trend visualization"""
    # This would show historical price trends
    # For now, showing a placeholder
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
        y=[market_summary.get('avg_price_per_sqft', 8000) * (1 - i*0.02) for i in range(6)],
        mode='lines+markers',
        name='Average Price/sqft',
        line=dict(color='#1f77b4', width=3)
    ))
    
    fig.update_layout(
        title='Price Trend (Last 6 Months)',
        xaxis_title='Month',
        yaxis_title='Price per sqft',
        hovermode='x unified'
    )
    
    return fig


def create_undervalued_zones_chart(undervalued_data):
    """Create scatter plot for undervalued zones"""
    if not undervalued_data:
        return go.Figure()
    
    df = pd.DataFrame(undervalued_data)
    
    fig = px.scatter(
        df,
        x='current_avg_price',
        y='appreciation_potential_36m',
        size='undervaluation_score',
        color='investment_recommendation',
        hover_data=['zone', 'rental_yield_delta'],
        title='Undervalued Zones Analysis',
        labels={
            'current_avg_price': 'Current Price (₹/sqft)',
            'appreciation_potential_36m': '36-Month Appreciation Potential (%)',
            'undervaluation_score': 'Undervaluation Score'
        },
        color_discrete_map={
            'strong_buy': '#00ff00',
            'buy': '#90EE90',
            'hold': '#FFD700',
            'avoid': '#ff0000'
        }
    )
    
    fig.update_layout(
        xaxis_title='Current Price per sqft (₹)',
        yaxis_title='36-Month Appreciation Potential (%)'
    )
    
    return fig


def main():
    """Main dashboard application"""
    
    # Load configuration
    config = load_config()
    
    # Header
    st.markdown('<h1 class="main-header">🏙️ Urban Growth Predictor</h1>', 
                unsafe_allow_html=True)
    st.markdown("---")
    
    # Sidebar
    with st.sidebar:
        st.header("Configuration")
        
        # City selection
        city = st.selectbox(
            "Select City",
            ["Delhi", "Mumbai", "Bangalore", "Chennai", "Kolkata", "Hyderabad"],
            index=0
        )
        
        # Time horizon
        horizon_months = st.slider(
            "Prediction Horizon (Months)",
            min_value=24,
            max_value=60,
            value=36,
            step=12
        )
        
        # Undervaluation threshold
        min_undervaluation_score = st.slider(
            "Minimum Undervaluation Score",
            min_value=0,
            max_value=100,
            value=50,
            step=5
        )
        
        st.markdown("---")
        
        # Refresh button
        if st.button("Refresh Data"):
            st.cache_data.clear()
            st.success("Data refreshed!")
        
        st.markdown("---")
        st.markdown("### About")
        st.markdown("""
        This dashboard provides predictive analytics for real estate investment decisions.
        
        **Growth Velocity Score (GVS)** combines:
        - Municipal infrastructure declarations
        - Market activity indicators
        - Price velocity trends
        - Rental absorption rates
        """)
    
    # Main content
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        market_summary = get_market_summary(city)
        st.metric(
            "Avg Price/sqft",
            f"₹{market_summary.get('avg_price_per_sqft', 0):,.0f}",
            delta="+2.5%"
        )
    
    with col2:
        st.metric(
            "Avg Rental Yield",
            f"{market_summary.get('avg_rental_yield', 0):.2f}%",
            delta="+0.3%"
        )
    
    with col3:
        st.metric(
            "Active Listings",
            f"{market_summary.get('total_active_listings', 0):,}",
            delta="+150"
        )
    
    with col4:
        st.metric(
            "Number of Zones",
            f"{market_summary.get('number_of_zones', 0)}",
            delta="+2"
        )
    
    st.markdown("---")
    
    # Tabs
    tab1, tab2, tab3, tab4 = st.tabs(["Growth Velocity", "Undervalued Zones", "Market Trends", "Zone Details"])
    
    with tab1:
        st.header("Growth Velocity Analysis")
        
        # Get GVS data
        gvs_data = get_growth_velocity_data(city, horizon_months)
        
        if not gvs_data:
            st.warning(f"No data available for {city}. Please run data ingestion first.")
        else:
            # Heat map
            st.subheader("Geospatial Heat Map")
            heat_map = create_heat_map(gvs_data, city)
            st_folium(heat_map, width=1200, height=500)
            
            st.markdown("---")
            
            # GVS Chart
            st.subheader("Growth Velocity Scores by Zone")
            gvs_chart = create_gvs_chart(gvs_data)
            st.plotly_chart(gvs_chart, use_container_width=True)
            
            st.markdown("---")
            
            # Top zones table
            st.subheader("Top Growth Zones")
            top_zones = pd.DataFrame(gvs_data[:10])
            st.dataframe(
                top_zones[[
                    'zone', 'total_gvs', 'growth_category',
                    'municipal_score', 'market_activity_score',
                    'price_velocity_score', 'rental_absorption_score',
                    'confidence_score'
                ]].round(2),
                use_container_width=True,
                hide_index=True
            )
    
    with tab2:
        st.header("Undervalued Zones")
        
        # Get undervalued zones
        undervalued_data = get_undervalued_zones(city, min_undervaluation_score)
        
        if not undervalued_data:
            st.warning(f"No undervalued zones found in {city} with current threshold.")
        else:
            # Scatter plot
            st.subheader("Undervalued Zones Analysis")
            undervalued_chart = create_undervalued_zones_chart(undervalued_data)
            st.plotly_chart(undervalued_chart, use_container_width=True)
            
            st.markdown("---")
            
            # Table
            st.subheader("Undervalued Zones Details")
            undervalued_df = pd.DataFrame(undervalued_data)
            st.dataframe(
                undervalued_df[[
                    'zone', 'current_avg_price', 'appreciation_potential_36m',
                    'rental_yield_delta', 'undervaluation_score',
                    'risk_level', 'investment_recommendation'
                ]].round(2),
                use_container_width=True,
                hide_index=True
            )
    
    with tab3:
        st.header("Market Trends")
        
        # Price trend chart
        st.subheader("Price Trends")
        price_chart = create_price_trend_chart(market_summary)
        st.plotly_chart(price_chart, use_container_width=True)
        
        st.markdown("---")
        
        # Market metrics
        st.subheader("Market Metrics")
        col1, col2 = st.columns(2)
        
        with col1:
            st.metric("Price Velocity", f"{market_summary.get('avg_price_velocity', 0):.2f}%")
            st.metric("Rental Yield", f"{market_summary.get('avg_rental_yield', 0):.2f}%")
        
        with col2:
            st.metric("Listing Density", f"{market_summary.get('total_active_listings', 0) / market_summary.get('number_of_zones', 1):.1f}")
            st.metric("Market Health", "Strong" if market_summary.get('avg_price_velocity', 0) > 5 else "Moderate")
    
    with tab4:
        st.header("Zone Details")
        
        # Zone selector
        if gvs_data:
            zone_names = [z['zone'] for z in gvs_data]
            selected_zone = st.selectbox("Select Zone", zone_names)
            
            # Find selected zone data
            zone_data = next((z for z in gvs_data if z['zone'] == selected_zone), None)
            
            if zone_data:
                # Zone metrics
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric("Total GVS", f"{zone_data['total_gvs']:.2f}")
                    st.metric("Category", zone_data['growth_category'].upper())
                
                with col2:
                    st.metric("Municipal Score", f"{zone_data['municipal_score']:.2f}")
                    st.metric("Market Activity", f"{zone_data['market_activity_score']:.2f}")
                
                with col3:
                    st.metric("Price Velocity", f"{zone_data['price_velocity_score']:.2f}")
                    st.metric("Rental Absorption", f"{zone_data['rental_absorption_score']:.2f}")
                
                st.markdown("---")
                
                # Radar chart
                st.subheader("Component Analysis")
                radar_chart = create_component_radar_chart(zone_data)
                st.plotly_chart(radar_chart, use_container_width=True)
                
                st.markdown("---")
                
                # Confidence
                st.subheader("Prediction Confidence")
                confidence = zone_data['confidence_score']
                st.progress(confidence)
                st.caption(f"Confidence Score: {confidence:.2%}")
        else:
            st.warning("No zone data available.")


if __name__ == '__main__':
    main()
