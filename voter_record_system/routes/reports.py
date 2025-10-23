from flask import Blueprint, render_template, request, send_file, jsonify, redirect, url_for, flash, make_response
from db.connection import execute_query
from flask_login import login_required
import pandas as pd
import io
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import seaborn as sns
import base64
from urllib.parse import unquote
import json
from io import BytesIO
from openpyxl import Workbook

reports_bp = Blueprint('reports', __name__)

# Add a template filter to format dates
@reports_bp.app_template_filter('strftime')
def _jinja2_filter_datetime(date_str, fmt=None):
    try:
        if isinstance(date_str, str):
            date_obj = datetime.strptime(date_str, '%Y-%m-%d')
        else:
            date_obj = date_str
        return date_obj.strftime(fmt or '%B %d, %Y')
    except:
        return date_str  # Return as is if there's an error

# Add this constant at the top of the file after the imports
BARANGAYS = [
    'POB I', 'POB II', 'POB III', 'POB IV', 'POB V', 'POB VI', 'POB VII', 
    'POB VIII', 'POB IX', 'POB X', 'POB XI', 'ADLAWAN', 'BAGO', 'BALIJUAGAN',
    'BANICA', 'BARRA', 'BATO', 'BAYBAY', 'BOLO', 'CABUGAO', 'CAGAY', 'COGON',
    'CULAJAO', 'CULASI', 'DAYAO', 'DINGINAN', 'DUMOLOG', 'GABU-AN',
    'INZO ARNALDO VILLAGE', 'JUMAGUICJIC', 'LANOT', 'LAWA-AN', 'LIBAS',
    'LIONG', 'LOCTUGAN', 'LONOY', 'MILIBILI', 'MONGPONG', 'OLOTAYAN',
    'PUNTA COGON', 'PUNTA TABUC', 'SAN JOSE', 'SIBAGUAN', 'TALON', 'TANQUE',
    'TANZA', 'TIZA'
]

@reports_bp.app_template_filter('b64encode')
def b64encode_filter(s):
    """Template filter to base64 encode a string"""
    if isinstance(s, str):
        return base64.urlsafe_b64encode(s.encode()).decode().rstrip('=')
    return ''

@reports_bp.route('/reports')
@login_required
def reports_dashboard():
    # Query to get the count of voters for each barangay
    query = """
    SELECT 
        BARANGAY,
        COUNT(*) as total_voters,
        COUNT(DISTINCT CASE WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN BL_NAME END) as total_leaders,
        COUNT(DISTINCT CASE WHEN RBH_NAME IS NOT NULL AND RBH_NAME != '' THEN RBH_NAME END) as total_rbh,
        COUNT(DISTINCT CASE WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN BHW_NAME END) as total_bhw,
        COUNT(DISTINCT CASE WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN TANOD_NAME END) as total_tanod
    FROM voters_record
    GROUP BY BARANGAY
    ORDER BY BARANGAY
    """
    barangay_counts = execute_query(query)
    
    # Get system-wide totals
    totals_query = """
    SELECT 
        COUNT(*) as total_voters,
        COUNT(DISTINCT CASE WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN BL_NAME END) as total_leaders,
        COUNT(DISTINCT CASE WHEN RBH_NAME IS NOT NULL AND RBH_NAME != '' THEN RBH_NAME END) as total_rbh,
        COUNT(DISTINCT CASE WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN BHW_NAME END) as total_bhw,
        COUNT(DISTINCT CASE WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN TANOD_NAME END) as total_tanod
    FROM voters_record
    """
    totals_result = execute_query(totals_query)
    
    # Get overall totals (counting all members, not just unique names)
    overall_query = """
    SELECT 
        COUNT(CASE WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN 1 END) as overall_leaders,
        COUNT(CASE WHEN RBH_NAME IS NOT NULL AND RBH_NAME != '' THEN 1 END) as overall_rbh,
        COUNT(CASE WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN 1 END) as overall_bhw,
        COUNT(CASE WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN 1 END) as overall_tanod
    FROM voters_record
    """
    overall_result = execute_query(overall_query)
    
    # Convert to dictionary for easy lookup
    barangay_data = {}
    for item in barangay_counts:
        barangay_data[item['BARANGAY']] = {
            'total_voters': item['total_voters'],
            'total_leaders': item['total_leaders'],
            'total_rbh': item['total_rbh'],
            'total_bhw': item['total_bhw'],
            'total_tanod': item['total_tanod']
        }
    
    # Update system_totals dictionary
    system_totals = {
        'total_voters': totals_result[0]['total_voters'],
        'total_leaders': totals_result[0]['total_leaders'] if totals_result else 0,
        'total_rbh': totals_result[0]['total_rbh'] if totals_result else 0,
        'total_bhw': totals_result[0]['total_bhw'] if totals_result else 0,
        'total_tanod': totals_result[0]['total_tanod'] if totals_result else 0,
        'overall_leaders': overall_result[0]['overall_leaders'] if overall_result else 0,
        'overall_rbh': overall_result[0]['overall_rbh'] if overall_result else 0,
        'overall_bhw': overall_result[0]['overall_bhw'] if overall_result else 0,
        'overall_tanod': overall_result[0]['overall_tanod'] if overall_result else 0
    }
    
    return render_template('reports/dashboard.html', 
                          barangay_data=barangay_data,
                          system_totals=system_totals)

@reports_bp.route('/reports/barangay_summary')
@reports_bp.route('/reports/barangay_summary/<barangay>')
@login_required
def barangay_summary(barangay=None):
    # Get the report type from query parameters
    report_type = request.args.get('type', 'Show All Records')
    
    if barangay:
        # Query for specific barangay voter list
        query = """
        SELECT 
            NO,
            VOTERS_NAME,
            BIRTHDATE,
            PRECINCT_NO,
            BARANGAY,
            SITIO,
            RICE_BENEFICIARY_1,
            RICE_BENEFICIARY_HEAD_2,
            BARANGAY_LEADER_3,
            BHW_4,
            TANOD_5,
            LEVEL_1,
            LEVEL_2,
            LEVEL_3,
            REMARKS,
            RB_FAMILY_RELATION,
            RBH_NAME,
            BL_NAME,
            BHW_NAME,
            TANOD_NAME,
            PHOTO,
            COLOR_HIGHLIGHT as COLOR
        FROM voters_record
        WHERE BARANGAY = %s
        ORDER BY NO
        """
        results = execute_query(query, (barangay,))
        
        # Process the results to add inline style for colors
        for result in results:
            if result['COLOR']:
                result['row_style'] = f"background-color: {result['COLOR']};"
            else:
                result['row_style'] = ""
                
        return render_template('reports/barangay_list.html', 
                             voters=results, 
                             barangay=barangay,
                             report_type=report_type)
    else:
        # Query for summary of all barangays
        query = """
        SELECT 
            BARANGAY,
            COUNT(*) as total_voters,
            SUM(CASE WHEN RICE_BENEFICIARY_1 = '1' THEN 1 ELSE 0 END) as rice_beneficiaries,
            SUM(CASE WHEN RICE_BENEFICIARY_HEAD_2 = '1' THEN 1 ELSE 0 END) as rice_beneficiary_heads,
            SUM(CASE WHEN BARANGAY_LEADER_3 = '1' THEN 1 ELSE 0 END) as barangay_leaders,
            SUM(CASE WHEN BHW_4 = '1' THEN 1 ELSE 0 END) as bhw_count,
            SUM(CASE WHEN TANOD_5 = '1' THEN 1 ELSE 0 END) as tanod_count,
            SUM(CASE WHEN LEVEL_1 = '1' THEN 1 ELSE 0 END) as level_1,
            SUM(CASE WHEN LEVEL_2 = '1' THEN 1 ELSE 0 END) as level_2,
            SUM(CASE WHEN LEVEL_3 = '1' THEN 1 ELSE 0 END) as level_3
        FROM voters_record
        GROUP BY BARANGAY
        ORDER BY BARANGAY
        """
        results = execute_query(query)
        return render_template('reports/barangay_summary.html', results=results)

@reports_bp.route('/reports/sitio_summary')
@login_required
def sitio_summary():
    query = """
    SELECT 
        BARANGAY,
        SITIO,
        COUNT(*) as total_voters,
        SUM(CASE WHEN RICE_BENEFICIARY_1 = '1' THEN 1 ELSE 0 END) as rice_beneficiaries,
        SUM(CASE WHEN RICE_BENEFICIARY_HEAD_2 = '1' THEN 1 ELSE 0 END) as rice_beneficiary_heads,
        SUM(CASE WHEN BARANGAY_LEADER_3 = '1' THEN 1 ELSE 0 END) as barangay_leaders
    FROM voters_record
    GROUP BY BARANGAY, SITIO
    ORDER BY BARANGAY, SITIO
    """
    results = execute_query(query)
    return render_template('reports/sitio_summary.html', results=results)

@reports_bp.route('/reports/leader_analysis')
@login_required
def leader_analysis():
    query = """
    SELECT 
        r.*,
        COALESCE(rb.beneficiary_count, 0) as beneficiary_count,
        COALESCE(bl.leader_count, 0) as leader_count
    FROM (
        SELECT DISTINCT RBH_NAME, BL_NAME
        FROM voters_record
        WHERE RBH_NAME IS NOT NULL OR BL_NAME IS NOT NULL
    ) r
    LEFT JOIN (
        SELECT RBH_NAME, COUNT(*) as beneficiary_count
        FROM voters_record
        WHERE RICE_BENEFICIARY_1 = '1'
        GROUP BY RBH_NAME
    ) rb ON r.RBH_NAME = rb.RBH_NAME
    LEFT JOIN (
        SELECT BL_NAME, COUNT(*) as leader_count
        FROM voters_record
        WHERE BARANGAY_LEADER_3 = '1'
        GROUP BY BL_NAME
    ) bl ON r.BL_NAME = bl.BL_NAME
    ORDER BY beneficiary_count DESC, leader_count DESC
    """
    results = execute_query(query)
    return render_template('reports/leader_analysis.html', results=results)

@reports_bp.route('/reports/export/<report_type>')
@login_required
def export(report_type):
    if report_type == 'barangay_summary':
        query = """
        SELECT 
            BARANGAY,
            COUNT(*) as total_voters,
            SUM(CASE WHEN RICE_BENEFICIARY_1 = '1' THEN 1 ELSE 0 END) as rice_beneficiaries,
            SUM(CASE WHEN RICE_BENEFICIARY_HEAD_2 = '1' THEN 1 ELSE 0 END) as rice_beneficiary_heads,
            SUM(CASE WHEN BARANGAY_LEADER_3 = '1' THEN 1 ELSE 0 END) as barangay_leaders,
            SUM(CASE WHEN LEVEL_1 = '1' THEN 1 ELSE 0 END) as level_1,
            SUM(CASE WHEN LEVEL_2 = '1' THEN 1 ELSE 0 END) as level_2,
            SUM(CASE WHEN LEVEL_3 = '1' THEN 1 ELSE 0 END) as level_3
        FROM voters_record
        GROUP BY BARANGAY
        ORDER BY BARANGAY
        """
        filename = 'barangay_summary'
    elif report_type == 'sitio_summary':
        query = """
        SELECT 
            BARANGAY,
            SITIO,
            COUNT(*) as total_voters,
            SUM(CASE WHEN RICE_BENEFICIARY_1 = '1' THEN 1 ELSE 0 END) as rice_beneficiaries,
            SUM(CASE WHEN RICE_BENEFICIARY_HEAD_2 = '1' THEN 1 ELSE 0 END) as rice_beneficiary_heads,
            SUM(CASE WHEN BARANGAY_LEADER_3 = '1' THEN 1 ELSE 0 END) as barangay_leaders
        FROM voters_record
        GROUP BY BARANGAY, SITIO
        ORDER BY BARANGAY, SITIO
        """
        filename = 'sitio_summary'
    elif report_type == 'leader_analysis':
        query = """
        SELECT 
            r.*,
            COALESCE(rb.beneficiary_count, 0) as beneficiary_count,
            COALESCE(bl.leader_count, 0) as leader_count
        FROM (
            SELECT DISTINCT RBH_NAME, BL_NAME
            FROM voters_record
            WHERE RBH_NAME IS NOT NULL OR BL_NAME IS NOT NULL
        ) r
        LEFT JOIN (
            SELECT RBH_NAME, COUNT(*) as beneficiary_count
            FROM voters_record
            WHERE RICE_BENEFICIARY_1 = '1'
            GROUP BY RBH_NAME
        ) rb ON r.RBH_NAME = rb.RBH_NAME
        LEFT JOIN (
            SELECT BL_NAME, COUNT(*) as leader_count
            FROM voters_record
            WHERE BARANGAY_LEADER_3 = '1'
            GROUP BY BL_NAME
        ) bl ON r.BL_NAME = bl.BL_NAME
        ORDER BY beneficiary_count DESC, leader_count DESC
        """
        filename = 'leader_analysis'
    else:
        return 'Invalid report type', 400

    results = execute_query(query)
    
    # Convert to DataFrame
    df = pd.DataFrame(results)
    
    # Create Excel file in memory
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Report')
    output.seek(0)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    download_name = f'{filename}_{timestamp}.xlsx'
    
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=download_name
    )

@reports_bp.route('/reports/charts/<chart_type>')
@login_required
def generate_chart(chart_type):
    if chart_type == 'barangay_distribution':
        query = """
        SELECT 
            BARANGAY,
            COUNT(*) as total_voters
        FROM voters_record
        GROUP BY BARANGAY
        ORDER BY total_voters DESC
        """
        results = execute_query(query)
        
        # Create DataFrame
        df = pd.DataFrame(results)
        
        # Create bar chart
        plt.figure(figsize=(12, 6))
        sns.barplot(data=df, x='BARANGAY', y='total_voters')
        plt.xticks(rotation=45, ha='right')
        plt.title('Voter Distribution by Barangay')
        plt.tight_layout()
        
        # Save to buffer
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        plt.close()
        
        return send_file(buf, mimetype='image/png')
    
    return 'Invalid chart type', 400

@reports_bp.route('/reports/bl_list')
@login_required
def bl_list():
    # Query for BL counts with split names
    query = """
    SELECT 
        v.BARANGAY,
        GROUP_CONCAT(DISTINCT v.BL_NAME) as all_leaders,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as total_leaders,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as total_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    barangay_data = {}
    total_unique_leaders = 0
    total_all_leaders = 0
    total_all_voters = 0
    
    for row in results:
        # Split and count unique leaders
        all_leaders = row['all_leaders'].split('/') if row['all_leaders'] else []
        unique_leaders = len(set(leader.strip() for leader in all_leaders))
        
        barangay_data[row['BARANGAY']] = {
            'total_unique_leaders': unique_leaders,
            'total_leaders': row['total_leaders'],
            'total_voters': row['total_voters']
        }
        
        total_unique_leaders += unique_leaders
        total_all_leaders += row['total_leaders']
        total_all_voters += row['total_voters']
    
    # Create ordered data using BARANGAYS constant
    ordered_data = {}
    
    for barangay in BARANGAYS:
        data = barangay_data.get(barangay, {
            'total_unique_leaders': 0,
            'total_leaders': 0,
            'total_voters': 0
        })
        
        ordered_data[barangay] = {
            'total_unique_leaders': data['total_unique_leaders'],
            'total_leaders': data['total_leaders'],
            'total_voters': data['total_voters'],
            'percentage': 0  # Will be calculated later
        }
    
    # Calculate percentages
    for barangay in ordered_data:
        if ordered_data[barangay]['total_voters'] > 0:
            ordered_data[barangay]['percentage'] = round(
                (ordered_data[barangay]['total_voters'] / total_all_voters) * 100, 1
            )
    
    return render_template(
        'reports/bl_list.html',
        barangay_data=ordered_data,
        total_unique_leaders=total_unique_leaders,
        total_all_leaders=total_all_leaders,
        total_all_voters=total_all_voters
    )

@reports_bp.route('/reports/bl_list_level2')
@login_required
def bl_list_level2():
    # Query for BL counts with split names and level 2 check
    query = """
    SELECT 
        v.BARANGAY,
        GROUP_CONCAT(DISTINCT v.BL_NAME) as all_leaders,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' AND v.LEVEL_2 = 1 THEN v.BL_NAME END) as total_leaders,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' AND v.LEVEL_2 = 1 THEN 1 END) as total_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    barangay_data = {}
    total_unique_leaders = 0
    total_all_leaders = 0
    total_all_voters = 0
    
    for row in results:
        # Split and count unique leaders
        all_leaders = row['all_leaders'].split('/') if row['all_leaders'] else []
        unique_leaders = len(set(leader.strip() for leader in all_leaders))
        
        barangay_data[row['BARANGAY']] = {
            'total_unique_leaders': unique_leaders,
            'total_leaders': row['total_leaders'],
            'total_voters': row['total_voters']
        }
        
        total_unique_leaders += unique_leaders
        total_all_leaders += row['total_leaders']
        total_all_voters += row['total_voters']
    
    # Create ordered data using BARANGAYS constant
    ordered_data = {}
    
    for barangay in BARANGAYS:
        data = barangay_data.get(barangay, {
            'total_unique_leaders': 0,
            'total_leaders': 0,
            'total_voters': 0
        })
        
        ordered_data[barangay] = {
            'total_unique_leaders': data['total_unique_leaders'],
            'total_leaders': data['total_leaders'],
            'total_voters': data['total_voters'],
            'percentage': 0  # Will be calculated later
        }
    
    # Calculate percentages
    for barangay in ordered_data:
        if ordered_data[barangay]['total_voters'] > 0:
            ordered_data[barangay]['percentage'] = round(
                (ordered_data[barangay]['total_voters'] / total_all_voters) * 100, 1
            )
    
    return render_template(
        'reports/bl_list_level2.html',
        barangay_data=ordered_data,
        total_unique_leaders=total_unique_leaders,
        total_all_leaders=total_all_leaders,
        total_all_voters=total_all_voters
    )

@reports_bp.route('/reports/bl_list_level2/<barangay>')
@login_required
def bl_list_level2_barangay(barangay):
    # Get the date parameter from request
    selected_date = request.args.get('date')

    # Base query
    base_query = """
    SELECT 
        BL_NAME as LEADER,
        COUNT(*) as NO_OF_VOTERS
    FROM voters_record 
    WHERE BL_NAME IS NOT NULL 
    AND BL_NAME != ''
    AND LEVEL_2 = 1
    AND BARANGAY = %s
    """
    
    params = [barangay]
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            base_query += """ AND (
                updated_at IS NULL 
                OR updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add grouping and ordering
    base_query += " GROUP BY BL_NAME ORDER BY BL_NAME"
    
    # Execute the query
    results = execute_query(base_query, tuple(params))
    
    # Format the data
    numbered_results = []
    total_voters = 0
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'LEADER': result['LEADER'],
            'NO_OF_VOTERS': result['NO_OF_VOTERS']
        })
        total_voters += result['NO_OF_VOTERS']

    # Format the selected date for display if provided
    formatted_date = None
    if selected_date:
        try:
            formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
        except ValueError:
            pass

    return render_template(
        'reports/bl_list_level2_detail.html',
        barangay=barangay,
        leaders=numbered_results,
        total_voters=total_voters,
        total_leaders=len(results),
        selected_date=selected_date,
        formatted_date=formatted_date,
        today_date=datetime.now().strftime('%Y-%m-%d')
    )

@reports_bp.route('/reports/bl_list/<barangay>')
@login_required
def bl_list_barangay(barangay):
    # Get the date parameter from request
    selected_date = request.args.get('date')

    # Base query
    base_query = """
    SELECT 
        BL_NAME as LEADER,
        COUNT(*) as NO_OF_VOTERS
    FROM voters_record 
    WHERE BL_NAME IS NOT NULL 
    AND BL_NAME != ''
    AND BARANGAY = %s
    AND (LEVEL_2 IS NULL OR LEVEL_2 != 1)
    """
    
    params = [barangay]
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            base_query += """ AND (
                updated_at IS NULL 
                OR updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add grouping and ordering
    base_query += " GROUP BY BL_NAME ORDER BY BL_NAME"
    
    # Execute the query
    results = execute_query(base_query, tuple(params))
    
    # Format the data
    numbered_results = []
    total_voters = 0
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'LEADER': result['LEADER'],
            'NO_OF_VOTERS': result['NO_OF_VOTERS']
        })
        total_voters += result['NO_OF_VOTERS']

    # Format the selected date for display if provided
    formatted_date = None
    if selected_date:
        try:
            formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
        except ValueError:
            pass

    # Add TRV and BL_COUNT queries for mini table
    trv_query = """
    SELECT COUNT(*) as TRV FROM voters_record WHERE BARANGAY = %s
    """
    trv_result = execute_query(trv_query, (barangay,))
    trv = trv_result[0]['TRV'] if trv_result else 0

    bl_count_query = """
    SELECT COUNT(DISTINCT BL_NAME) as BL_COUNT FROM voters_record WHERE BL_NAME IS NOT NULL AND BL_NAME != '' AND BARANGAY = %s
    """
    bl_count_result = execute_query(bl_count_query, (barangay,))
    bl_count = bl_count_result[0]['BL_COUNT'] if bl_count_result else 0

    return render_template(
        'reports/bl_list_detail.html',
        barangay=barangay,
        leaders=numbered_results,
        total_voters=total_voters,
        total_leaders=len(results),
        selected_date=selected_date,
        formatted_date=formatted_date,
        today_date=datetime.now().strftime('%Y-%m-%d'),
        trv=trv,
        bl_count=bl_count
    )

@reports_bp.route('/reports/rbh_list')
@login_required
def rbh_list():
    # Query for RBH counts
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(DISTINCT CASE WHEN v.RBH_NAME IS NOT NULL AND v.RBH_NAME != '' THEN v.RBH_NAME END) as total_rbh,
        COUNT(CASE WHEN v.RBH_NAME IS NOT NULL AND v.RBH_NAME != '' THEN 1 END) as total_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    rbh_data = {row['BARANGAY']: {
        'total_rbh': row['total_rbh'],
        'total_voters': row['total_voters']
    } for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_rbh = 0
    total_voters = 0
    
    for barangay in BARANGAYS:
        data = rbh_data.get(barangay, {'total_rbh': 0, 'total_voters': 0})
        
        ordered_data.append({
            'barangay': barangay,
            'total_rbh': data['total_rbh'],
            'total_voters': data['total_voters']
        })
        
        total_rbh += data['total_rbh']
        total_voters += data['total_voters']
    
    return render_template(
        'reports/rbh_list.html',
        barangay_data=ordered_data,
        total_rbh=total_rbh,
        total_voters=total_voters
    )

@reports_bp.route('/reports/rbh_list/<barangay>')
@login_required
def rbh_list_barangay(barangay):
    query = """
    SELECT 
        r1.RBH_NAME as LEADER,
        SUM(CASE 
            WHEN r1.BARANGAY = %s THEN 1 
            ELSE 0 
        END) as NO_OF_VOTERS,
        SUM(CASE WHEN r1.BARANGAY != %s THEN 1 ELSE 0 END) as OTHER_BARANGAY_COUNT,
        GROUP_CONCAT(DISTINCT CASE WHEN r1.BARANGAY != %s THEN r1.BARANGAY ELSE NULL END) as OTHER_BARANGAYS
    FROM voters_record r1
    WHERE r1.RBH_NAME IN (
        SELECT DISTINCT r2.RBH_NAME 
        FROM voters_record r2 
        WHERE r2.BARANGAY = %s 
        AND r2.RBH_NAME IS NOT NULL 
        AND r2.RBH_NAME != ''
    )
    AND r1.RBH_NAME IS NOT NULL 
    AND r1.RBH_NAME != ''
    GROUP BY r1.RBH_NAME 
    ORDER BY r1.RBH_NAME
    """
    results = execute_query(query, (barangay, barangay, barangay, barangay))
    
    # Format the data
    numbered_results = []
    total_voters = 0
    total_other_barangay = 0
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'LEADER': result['LEADER'],
            'NO_OF_VOTERS': result['NO_OF_VOTERS'],
            'OTHER_BARANGAY_COUNT': result['OTHER_BARANGAY_COUNT'],
            'OTHER_BARANGAYS': result['OTHER_BARANGAYS'] if result['OTHER_BARANGAYS'] else ''
        })
        total_voters += result['NO_OF_VOTERS']
        total_other_barangay += result['OTHER_BARANGAY_COUNT']

    return render_template(
        'reports/rbh_list_detail.html',
        barangay=barangay,
        leaders=numbered_results,
        total_voters=total_voters,
        total_leaders=len(results),
        total_other_barangay=total_other_barangay
    )

@reports_bp.route('/reports/rbh_members/<rbh_name>')
@login_required
def rbh_members(rbh_name):
    query = """
    SELECT 
        r1.RBH_NAME,
        r1.OTHER_BARANGAY_COUNT,
        r1.OTHER_BARANGAYS,
        r2.VOTERS_NAME,
        r2.BARANGAY
    FROM (
        SELECT 
            RBH_NAME,
            COUNT(CASE WHEN BARANGAY != %s THEN 1 END) as OTHER_BARANGAY_COUNT,
            GROUP_CONCAT(DISTINCT CASE WHEN BARANGAY != %s THEN BARANGAY END) as OTHER_BARANGAYS
        FROM voters_record
        WHERE RBH_NAME = %s
        GROUP BY RBH_NAME
    ) r1
    JOIN voters_record r2 ON r1.RBH_NAME = r2.RBH_NAME
    WHERE r2.BARANGAY != %s
    ORDER BY r2.BARANGAY, r2.VOTERS_NAME
    """
    
    # First get the RBH's main barangay
    barangay_query = """
    SELECT BARANGAY 
    FROM voters_record 
    WHERE RBH_NAME = %s 
    GROUP BY BARANGAY 
    ORDER BY COUNT(*) DESC 
    LIMIT 1
    """
    barangay_result = execute_query(barangay_query, (rbh_name,))
    main_barangay = barangay_result[0]['BARANGAY'] if barangay_result else None
    
    # Then get all members from other barangays
    results = execute_query(query, (main_barangay, main_barangay, rbh_name, main_barangay))
    
    return jsonify({
        'members': [{
            'name': r['VOTERS_NAME'],
            'barangay': r['BARANGAY']
        } for r in results]
    })

@reports_bp.route('/reports/rbh_voters/<barangay>/<rbh>')
@login_required
def rbh_voters_list(barangay, rbh):
    try:
        # Decode the base64 RBH name
        rbh = unquote(base64.urlsafe_b64decode(rbh + '=' * (-len(rbh) % 4)).decode())
    except:
        # If decoding fails, use the RBH name as-is
        pass

    query = """
    SELECT 
        NO,
        VOTERS_NAME,
        BIRTHDATE,
        PRECINCT_NO,
        SITIO
    FROM voters_record 
    WHERE BARANGAY = %s
    AND RBH_NAME = %s
    ORDER BY VOTERS_NAME
    """
    results = execute_query(query, (barangay, rbh))
    
    # Format the data
    numbered_results = []
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'RECORD_NO': result['NO'],
            'VOTERS_NAME': result['VOTERS_NAME'],
            'BIRTHDATE': result['BIRTHDATE'],
            'PRECINCT_NO': result['PRECINCT_NO'],
            'SITIO': result['SITIO']
        })

    # Return just the data as JSON instead of rendering a template
    return jsonify({
        'voters': numbered_results,
        'total_voters': len(results),
        'barangay': barangay,
        'leader': rbh
    })

@reports_bp.route('/reports/bl_voters/<barangay>/<leader>')
@login_required
def bl_voters_list(barangay, leader):
    try:
        # Decode the base64 leader name
        leader = unquote(base64.urlsafe_b64decode(leader + '=' * (-len(leader) % 4)).decode())
    except:
        # If decoding fails, use the leader name as-is
        pass

    # Get the date parameter from request
    selected_date = request.args.get('date')

    # Base query
    base_query = """
    SELECT 
        NO,
        VOTERS_NAME,
        BIRTHDATE,
        PRECINCT_NO,
        SITIO
    FROM voters_record 
    WHERE BARANGAY = %s
    AND BL_NAME = %s
    AND (LEVEL_2 IS NULL OR LEVEL_2 != 1)
    """
    
    params = [barangay, leader]
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            base_query += """ AND (
                updated_at IS NULL 
                OR updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add ordering
    base_query += " ORDER BY VOTERS_NAME"
    
    # Execute the query
    results = execute_query(base_query, tuple(params))
    
    # Format the data
    numbered_results = []
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'RECORD_NO': result['NO'],
            'VOTERS_NAME': result['VOTERS_NAME'],
            'BIRTHDATE': result['BIRTHDATE'],
            'PRECINCT_NO': result['PRECINCT_NO'],
            'SITIO': result['SITIO']
        })

    # Format the selected date for display if provided
    formatted_date = None
    if selected_date:
        try:
            formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
        except ValueError:
            pass

    return render_template(
        'reports/bl_voters_list.html',
        barangay=barangay,
        leader=leader,
        voters=numbered_results,
        total_voters=len(results),
        selected_date=selected_date,
        formatted_date=formatted_date
    )

@reports_bp.route('/reports/print_summary')
@login_required
def print_barangay_summary():
    # Get the date parameter and format it
    selected_date = request.args.get('date')
    
    # Modified query to get all data
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(v.NO) as total_voters,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as total_leaders,
        SUM(CASE WHEN DATE(v.updated_at) = STR_TO_DATE(%s, '%Y-%m-%d') THEN 1 ELSE 0 END) as updates_today
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query, (selected_date,))
    
    # Convert results to dictionary for easy lookup
    barangay_data = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_voters = 0
    total_leaders = 0
    total_updates = 0
    
    for barangay in BARANGAYS:
        data = barangay_data.get(barangay, {
            'total_voters': 0,
            'total_leaders': 0,
            'updates_today': 0
        })
        
        ordered_data.append({
            'BARANGAY': barangay,
            'total_voters': data.get('total_voters', 0),
            'total_leaders': data.get('total_leaders', 0),
            'updates_today': data.get('updates_today', 0)
        })
        
        total_voters += data.get('total_voters', 0)
        total_leaders += data.get('total_leaders', 0)
        total_updates += data.get('updates_today', 0)
    
    # Format the selected date for display
    formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
    
    return render_template(
        'reports/print_summary.html',
        barangay_counts=ordered_data,
        system_totals={
            'total_voters': total_voters,
            'total_leaders': total_leaders,
            'updates_today': total_updates
        },
        selected_date=formatted_date,
        timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    )

@reports_bp.route('/reports/print_consolidated')
@login_required
def print_consolidated():
    # Get the date parameter
    selected_date = request.args.get('date')
    
    # Modified query to get all data
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(*) as total_updated,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as total_listed,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as total_leaders
    FROM voters_record v
    WHERE DATE(v.updated_at) = STR_TO_DATE(%s, '%Y-%m-%d')
    GROUP BY v.BARANGAY
    """
    results = execute_query(query, (selected_date,))
    
    # Get total voters for each barangay
    total_voters_query = """
    SELECT 
        BARANGAY,
        COUNT(*) as total_voters
    FROM voters_record
    GROUP BY BARANGAY
    """
    total_voters_results = execute_query(total_voters_query)
    
    # Create dictionaries for lookups
    updated_data = {row['BARANGAY']: row for row in results}
    total_voters_data = {row['BARANGAY']: row['total_voters'] for row in total_voters_results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_trv = 0
    total_listed = 0
    total_leaders = 0
    
    for barangay in BARANGAYS:
        trv = total_voters_data.get(barangay, 0)
        data = updated_data.get(barangay, {
            'total_updated': 0,
            'total_listed': 0,
            'total_leaders': 0
        })
        
        listed = data.get('total_listed', 0)
        percentage = (listed / trv * 100) if trv > 0 else 0
        
        ordered_data.append({
            'name': barangay,
            'trv': trv,
            'total_listed': listed,
            'total_leaders': data.get('total_leaders', 0),
            'percentage': round(percentage, 1)
        })
        
        total_trv += trv
        total_listed += listed
        total_leaders += data.get('total_leaders', 0)
    
    # Calculate system-wide percentage
    total_percentage = (total_listed / total_trv * 100) if total_trv > 0 else 0
    
    # Format the selected date for display
    formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
    
    return render_template(
        'reports/print_consolidated.html',
        barangay_data=ordered_data,
        totals={
            'trv': total_trv,
            'total_listed': total_listed,
            'total_leaders': total_leaders,
            'percentage': round(total_percentage, 1)
        },
        selected_date=formatted_date,
        current_date=datetime.now().strftime('%B %d, %Y')
    )

@reports_bp.route('/reports/print_overall')
@login_required
def print_overall():
    # Get the date parameter
    selected_date = request.args.get('date')
    
    # Query for overall barangay statistics
    # This query will get all data that exists up to the selected date
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(*) as total_voters,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as total_listed,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as total_leaders
    FROM voters_record v
    WHERE v.updated_at IS NOT NULL 
    AND DATE(v.updated_at) <= STR_TO_DATE(%s, '%Y-%m-%d')
    GROUP BY v.BARANGAY
    """
    results = execute_query(query, (selected_date,))
    
    # Get total voters for each barangay (regardless of update date)
    total_voters_query = """
    SELECT 
        BARANGAY,
        COUNT(*) as total_voters
    FROM voters_record
    GROUP BY BARANGAY
    """
    total_voters_results = execute_query(total_voters_query)
    total_voters_dict = {row['BARANGAY']: row['total_voters'] for row in total_voters_results}
    
    # Convert results to dictionary for easy lookup
    barangay_data_dict = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_trv = 0
    total_listed = 0
    total_leaders = 0
    
    for barangay in BARANGAYS:
        # Get the total voters for this barangay
        trv = total_voters_dict.get(barangay, 0)
        
        # Get the data for records updated up to selected date
        data = barangay_data_dict.get(barangay, {
            'total_voters': 0,
            'total_listed': 0,
            'total_leaders': 0
        })
        
        listed = data.get('total_listed', 0)
        leaders = data.get('total_leaders', 0)
        percentage = (listed / trv * 100) if trv > 0 else 0
        
        ordered_data.append({
            'name': barangay,
            'trv': trv,
            'total_listed': listed,
            'total_leaders': leaders,
            'percentage': round(percentage, 1)
        })
        
        total_trv += trv
        total_listed += listed
        total_leaders += leaders
    
    # Calculate system-wide percentage
    total_percentage = (total_listed / total_trv * 100) if total_trv > 0 else 0
    
    # Format the selected date for display
    formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
    
    return render_template(
        'reports/print_overall.html',
        barangay_data=ordered_data,
        totals={
            'trv': total_trv,
            'total_listed': total_listed,
            'total_leaders': total_leaders,
            'percentage': round(total_percentage, 1)
        },
        current_date=formatted_date
    )

@reports_bp.route('/reports/print_overall_bhw')
@login_required
def print_overall_bhw():
    # Get the date parameter
    selected_date = request.args.get('date')
    
    # Base query for overall barangay statistics including BHW members
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(*) as total_voters,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as total_listed,
        COUNT(CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN 1 END) as total_listed_bhw,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as total_leaders,
        COUNT(DISTINCT CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN v.BHW_NAME END) as total_bhw
    FROM voters_record v
    WHERE 1=1
    """
    
    params = []
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            query += """ AND (
                v.updated_at IS NULL 
                OR v.updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add group by
    query += " GROUP BY v.BARANGAY"
    
    # Execute query
    results = execute_query(query, tuple(params) if params else None)
    
    # Convert results to dictionary for easy lookup
    barangay_data_dict = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_trv = 0
    total_listed = 0
    total_listed_bhw = 0
    total_leaders = 0
    total_bhw = 0
    
    for barangay in BARANGAYS:
        data = barangay_data_dict.get(barangay, {
            'total_voters': 0,
            'total_listed': 0,
            'total_listed_bhw': 0,
            'total_leaders': 0,
            'total_bhw': 0
        })
        
        trv = data.get('total_voters', 0)
        listed = data.get('total_listed', 0)
        listed_bhw = data.get('total_listed_bhw', 0)
        leaders = data.get('total_leaders', 0)
        bhw = data.get('total_bhw', 0)
        percentage = (listed / trv * 100) if trv > 0 else 0
        
        ordered_data.append({
            'name': barangay,
            'trv': trv,
            'total_listed': listed,
            'total_listed_bhw': listed_bhw,
            'total_leaders': leaders,
            'total_bhw': bhw,
            'percentage': round(percentage, 1)
        })
        
        total_trv += trv
        total_listed += listed
        total_listed_bhw += listed_bhw
        total_leaders += leaders
        total_bhw += bhw
    
    # Calculate system-wide percentage
    total_percentage = (total_listed / total_trv * 100) if total_trv > 0 else 0
    
    # Format the selected date for display
    formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y') if selected_date else datetime.now().strftime('%B %d, %Y')
    
    return render_template(
        'reports/print_overall_bhw.html',
        barangay_data=ordered_data,
        totals={
            'trv': total_trv,
            'total_listed': total_listed,
            'total_listed_bhw': total_listed_bhw,
            'total_leaders': total_leaders,
            'total_bhw': total_bhw,
            'percentage': round(total_percentage, 1)
        },
        current_date=formatted_date
    )

@reports_bp.route('/reports/export_overall_bhw')
@login_required
def export_overall_bhw():
    # Query for overall barangay statistics including BHW members
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(*) as total_voters,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as total_listed,
        COUNT(CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN 1 END) as total_listed_bhw,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as total_leaders,
        COUNT(DISTINCT CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN v.BHW_NAME END) as total_bhw
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    barangay_data_dict = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_trv = 0
    total_listed = 0
    total_listed_bhw = 0
    total_leaders = 0
    total_bhw = 0
    
    for barangay in BARANGAYS:
        data = barangay_data_dict.get(barangay, {
            'total_voters': 0,
            'total_listed': 0,
            'total_listed_bhw': 0,
            'total_leaders': 0,
            'total_bhw': 0
        })
        
        trv = data.get('total_voters', 0)
        listed = data.get('total_listed', 0)
        listed_bhw = data.get('total_listed_bhw', 0)
        leaders = data.get('total_leaders', 0)
        bhw = data.get('total_bhw', 0)
        percentage = (listed / trv * 100) if trv > 0 else 0
        
        ordered_data.append({
            'No.': len(ordered_data) + 1,
            'Barangay': barangay,
            'TRV': trv,
            'Total Listed': listed,
            'Total Listed BHW': listed_bhw,
            'Total Leaders': leaders,
            'Total BHW': bhw,
            'Percentage': f"{round(percentage, 1)}%"
        })
        
        total_trv += trv
        total_listed += listed
        total_listed_bhw += listed_bhw
        total_leaders += leaders
        total_bhw += bhw
    
    # Calculate system-wide percentage
    total_percentage = (total_listed / total_trv * 100) if total_trv > 0 else 0
    
    # Add totals row
    ordered_data.append({
        'No.': '',
        'Barangay': 'TOTAL',
        'TRV': total_trv,
        'Total Listed': total_listed,
        'Total Listed BHW': total_listed_bhw,
        'Total Leaders': total_leaders,
        'Total BHW': total_bhw,
        'Percentage': f"{round(total_percentage, 1)}%"
    })
    
    # Create Excel file in memory
    output = io.BytesIO()
    
    # Create ExcelWriter object
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        # Convert to DataFrame
        df = pd.DataFrame(ordered_data)
        
        # Write DataFrame to Excel
        df.to_excel(writer, sheet_name='Overall Report with BHW', index=False)
        
        # Get workbook and worksheet objects
        workbook = writer.book
        worksheet = writer.sheets['Overall Report with BHW']
        
        # Define formats
        header_format = workbook.add_format({
            'bold': True,
            'border': 1,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#f0f0f0'
        })
        
        cell_format = workbook.add_format({
            'border': 1,
            'align': 'center',
            'valign': 'vcenter'
        })
        
        # Set column widths
        worksheet.set_column('A:A', 5)   # No.
        worksheet.set_column('B:B', 20)  # Barangay
        worksheet.set_column('C:C', 10)  # TRV
        worksheet.set_column('D:D', 12)  # Total Listed
        worksheet.set_column('E:E', 15)  # Total Listed BHW
        worksheet.set_column('F:F', 12)  # Total Leaders
        worksheet.set_column('G:G', 12)  # Total BHW
        worksheet.set_column('H:H', 12)  # Percentage
        
        # Format headers
        for col_num, value in enumerate(df.columns.values):
            worksheet.write(0, col_num, value, header_format)
        
        # Format cells
        for row_num in range(len(df)):
            for col_num in range(len(df.columns)):
                worksheet.write(row_num + 1, col_num, df.iloc[row_num, col_num], cell_format)
        
        # Add title
        title_format = workbook.add_format({
            'bold': True,
            'font_size': 14,
            'align': 'center',
            'valign': 'vcenter'
        })
        worksheet.merge_range('A1:H1', 'DAILY OVERALL CONSOLIDATED REPORT', title_format)
        worksheet.merge_range('A2:H2', f'As of {datetime.now().strftime("%B %d, %Y")}', title_format)
        
        # Move the data down two rows to accommodate the title
        worksheet.write_row('A3', df.columns, header_format)
        for row_num in range(len(df)):
            worksheet.write_row(row_num + 3, 0, df.iloc[row_num], cell_format)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    download_name = f'overall_report_with_bhw_{timestamp}.xlsx'
    
    # Prepare the response
    output.seek(0)
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=download_name
    )

@reports_bp.route('/reports/bhw_list')
@login_required
def bhw_list():
    # Query for BHW counts
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(DISTINCT CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN v.BHW_NAME END) as total_bhw,
        COUNT(CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN 1 END) as total_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    bhw_data = {row['BARANGAY']: {
        'total_bhw': row['total_bhw'],
        'total_voters': row['total_voters']
    } for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_bhw = 0
    total_voters = 0
    
    for barangay in BARANGAYS:
        data = bhw_data.get(barangay, {'total_bhw': 0, 'total_voters': 0})
        
        ordered_data.append({
            'barangay': barangay,
            'total_bhw': data['total_bhw'],
            'total_voters': data['total_voters']
        })
        
        total_bhw += data['total_bhw']
        total_voters += data['total_voters']
    
    return render_template(
        'reports/bhw_list.html',
        barangay_data=ordered_data,
        total_bhw=total_bhw,
        total_voters=total_voters
    )

@reports_bp.route('/reports/bhw_list/<barangay>')
@login_required
def bhw_list_barangay(barangay):
    query = """
    SELECT 
        BHW_NAME as NAME,
        COUNT(*) as NO_OF_VOTERS
    FROM voters_record 
    WHERE BHW_NAME IS NOT NULL 
    AND BHW_NAME != ''
    AND BARANGAY = %s
    GROUP BY BHW_NAME 
    ORDER BY BHW_NAME
    """
    results = execute_query(query, (barangay,))
    
    # Format the data
    numbered_results = []
    total_voters = 0
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'NAME': result['NAME'],
            'NO_OF_VOTERS': result['NO_OF_VOTERS']
        })
        total_voters += result['NO_OF_VOTERS']

    # Add TRV query for mini table
    trv_query = """
    SELECT COUNT(*) as TRV FROM voters_record WHERE BARANGAY = %s
    """
    trv_result = execute_query(trv_query, (barangay,))
    trv = trv_result[0]['TRV'] if trv_result else 0

    return render_template(
        'reports/bhw_list_detail.html',
        barangay=barangay,
        bhw_list=numbered_results,
        total_voters=total_voters,
        total_bhw=len(results),
        trv=trv
    )

@reports_bp.route('/reports/bhw_all_voters')
@login_required
def bhw_all_voters():
    # Get the date parameter from request
    selected_date = request.args.get('date')
    # Get the barangay parameter from request
    selected_barangay = request.args.get('barangay')
    
    # Base query
    base_query = """
    SELECT 
        NO,
        VOTERS_NAME,
        BARANGAY,
        BHW_NAME,
        PRECINCT_NO,
        SITIO,
        updated_at
    FROM voters_record 
    WHERE BHW_NAME IS NOT NULL 
    AND BHW_NAME != ''
    """
    
    params = []
    
    # Add barangay filter if specified
    if selected_barangay:
        base_query += " AND BARANGAY = %s"
        params.append(selected_barangay)
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            base_query += """ AND (
                updated_at IS NULL 
                OR updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add ordering
    base_query += " ORDER BY BARANGAY, VOTERS_NAME"
    
    # Execute query
    results = execute_query(base_query, tuple(params) if params else None)
    
    # Format the data
    numbered_results = []
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'VOTERS_NAME': result['VOTERS_NAME'],
            'BARANGAY': result['BARANGAY'],
            'BHW_NAME': result['BHW_NAME'],
            'PRECINCT_NO': result['PRECINCT_NO'],
            'SITIO': result['SITIO'] or ''
        })

    # Format the selected date for display if provided
    formatted_date = None
    if selected_date:
        try:
            formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
        except ValueError:
            pass

    return render_template(
        'reports/bhw_all_voters.html',
        voters=numbered_results,
        total_voters=len(results),
        selected_date=selected_date,
        formatted_date=formatted_date,
        today_date=datetime.now().strftime('%Y-%m-%d'),
        barangays=BARANGAYS,
        selected_barangay=selected_barangay
    )

@reports_bp.route('/reports/tanod_list')
@login_required
def tanod_list():
    # Query for Tanod counts
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(DISTINCT CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN v.TANOD_NAME END) as total_tanod,
        COUNT(CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN 1 END) as total_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    tanod_data = {row['BARANGAY']: {
        'total_tanod': row['total_tanod'],
        'total_voters': row['total_voters']
    } for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_tanod = 0
    total_voters = 0
    
    for barangay in BARANGAYS:
        data = tanod_data.get(barangay, {'total_tanod': 0, 'total_voters': 0})
        
        ordered_data.append({
            'barangay': barangay,
            'total_tanod': data['total_tanod'],
            'total_voters': data['total_voters']
        })
        
        total_tanod += data['total_tanod']
        total_voters += data['total_voters']
    
    return render_template(
        'reports/tanod_list.html',
        barangay_data=ordered_data,
        total_tanod=total_tanod,
        total_voters=total_voters
    )

@reports_bp.route('/reports/tanod_all_voters')
@login_required
def tanod_all_voters():
    # Get the date parameter from request
    selected_date = request.args.get('date')
    selected_barangay = request.args.get('barangay')
    
    # Base query for all tanod voters with detailed voter information
    query = """
    SELECT 
        v.BARANGAY,
        v.TANOD_NAME,
        v.VOTERS_NAME,
        v.PRECINCT_NO,
        v.SITIO
    FROM voters_record v
    WHERE v.TANOD_NAME IS NOT NULL 
    AND v.TANOD_NAME != ''
    """
    
    params = []
    
    # Add barangay filter if specified
    if selected_barangay:
        query += " AND v.BARANGAY = %s"
        params.append(selected_barangay)
    
    # Add date filter if specified
    if selected_date:
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            query += """ AND (
                v.updated_at IS NULL 
                OR v.updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            pass
    
    # Add order by
    query += """
    ORDER BY v.BARANGAY, v.TANOD_NAME, v.VOTERS_NAME
    """
    
    # Execute query
    results = execute_query(query, tuple(params) if params else None)
    
    # Format the data
    numbered_results = []
    total_voters = 0
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'BARANGAY': result['BARANGAY'],
            'TANOD_NAME': result['TANOD_NAME'],
            'VOTERS_NAME': result['VOTERS_NAME'],
            'PRECINCT_NO': result['PRECINCT_NO'],
            'SITIO': result['SITIO'] or ''
        })
        total_voters += 1
    
    # Get unique tanod count
    unique_tanod = len(set(result['TANOD_NAME'] for result in results))
    
    # Format the selected date for display
    formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y') if selected_date else datetime.now().strftime('%B %d, %Y')
    
    return render_template(
        'reports/tanod_all_voters.html',
        voter_list=numbered_results,
        total_voters=total_voters,
        total_tanod=unique_tanod,
        selected_date=selected_date,
        formatted_date=formatted_date,
        barangays=BARANGAYS,
        selected_barangay=selected_barangay,
        now=datetime.now
    )

@reports_bp.route('/reports/tanod_list/<barangay>')
@login_required
def tanod_list_barangay(barangay):
    query = """
    SELECT 
        TANOD_NAME as NAME,
        COUNT(*) as NO_OF_VOTERS
    FROM voters_record 
    WHERE TANOD_NAME IS NOT NULL 
    AND TANOD_NAME != ''
    AND BARANGAY = %s
    GROUP BY TANOD_NAME 
    ORDER BY TANOD_NAME
    """
    results = execute_query(query, (barangay,))
    
    # Format the data
    numbered_results = []
    total_voters = 0
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'NAME': result['NAME'],
            'NO_OF_VOTERS': result['NO_OF_VOTERS']
        })
        total_voters += result['NO_OF_VOTERS']

    # Add TRV query for mini table
    trv_query = """
    SELECT COUNT(*) as TRV FROM voters_record WHERE BARANGAY = %s
    """
    trv_result = execute_query(trv_query, (barangay,))
    trv = trv_result[0]['TRV'] if trv_result else 0

    return render_template(
        'reports/tanod_list_detail.html',
        barangay=barangay,
        tanod_list=numbered_results,
        total_voters=total_voters,
        total_tanod=len(results),
        trv=trv
    )

@reports_bp.route('/reports/bhw_voters/<barangay>/<bhw>')
@login_required
def bhw_voters_list(barangay, bhw):
    try:
        # Decode the base64 BHW name
        bhw = unquote(base64.urlsafe_b64decode(bhw + '=' * (-len(bhw) % 4)).decode())
    except:
        # If decoding fails, use the BHW name as-is
        pass

    query = """
    SELECT 
        NO,
        VOTERS_NAME,
        BIRTHDATE,
        PRECINCT_NO,
        SITIO
    FROM voters_record 
    WHERE BARANGAY = %s
    AND BHW_NAME = %s
    ORDER BY VOTERS_NAME
    """
    results = execute_query(query, (barangay, bhw))
    
    # Format the data for JSON response
    voters_list = []
    for i, result in enumerate(results, 1):
        voters_list.append({
            'NO': i,
            'VOTERS_NAME': result['VOTERS_NAME'],
            'PRECINCT_NO': result['PRECINCT_NO'],
            'SITIO': result['SITIO'] or ''
        })

    # Return JSON response
    return jsonify({
        'voters': voters_list,
        'total_voters': len(results),
        'barangay': barangay,
        'leader': bhw
    })

@reports_bp.route('/reports/tanod_voters/<barangay>/<tanod>')
@login_required
def tanod_voters_list(barangay, tanod):
    try:
        # Decode the base64 TANOD name
        tanod = unquote(base64.urlsafe_b64decode(tanod + '=' * (-len(tanod) % 4)).decode())
    except:
        # If decoding fails, use the TANOD name as-is
        pass

    query = """
    SELECT 
        NO,
        VOTERS_NAME,
        BIRTHDATE,
        PRECINCT_NO,
        SITIO
    FROM voters_record 
    WHERE BARANGAY = %s
    AND TANOD_NAME = %s
    ORDER BY VOTERS_NAME
    """
    results = execute_query(query, (barangay, tanod))
    
    # Format the data for JSON response
    voters_list = []
    for i, result in enumerate(results, 1):
        voters_list.append({
            'NO': i,
            'VOTERS_NAME': result['VOTERS_NAME'],
            'PRECINCT_NO': result['PRECINCT_NO'],
            'SITIO': result['SITIO'] or ''
        })

    # Return JSON response
    return jsonify({
        'voters': voters_list,
        'total_voters': len(results),
        'barangay': barangay,
        'leader': tanod
    })

@reports_bp.route('/reports/print_rbh_summary')
@login_required
def print_rbh_summary():
    # Query for RBH counts
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(DISTINCT CASE WHEN v.RBH_NAME IS NOT NULL AND v.RBH_NAME != '' THEN v.RBH_NAME END) as total_rbh,
        COUNT(CASE WHEN v.RBH_NAME IS NOT NULL AND v.RBH_NAME != '' THEN 1 END) as total_beneficiaries
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    rbh_data = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_rbh = 0
    total_beneficiaries = 0
    
    for idx, barangay in enumerate(BARANGAYS, 1):
        data = rbh_data.get(barangay, {
            'total_rbh': 0,
            'total_beneficiaries': 0
        })
        
        ordered_data.append({
            'no': idx,
            'barangay': barangay,
            'total_rbh': data.get('total_rbh', 0),
            'total_beneficiaries': data.get('total_beneficiaries', 0)
        })
        
        total_rbh += data.get('total_rbh', 0)
        total_beneficiaries += data.get('total_beneficiaries', 0)
    
    return render_template(
        'reports/print_rbh_summary.html',
        barangay_data=ordered_data,
        total_rbh=total_rbh,
        total_beneficiaries=total_beneficiaries,
        current_date=datetime.now().strftime('%B %d, %Y')
    )

@reports_bp.route('/reports/print_bhw_summary')
@login_required
def print_bhw_summary():
    # Query for BHW counts
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(DISTINCT CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN v.BHW_NAME END) as total_bhw,
        COUNT(CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN 1 END) as total_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    bhw_data = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_bhw = 0
    total_voters = 0
    
    for idx, barangay in enumerate(BARANGAYS, 1):
        data = bhw_data.get(barangay, {
            'total_bhw': 0,
            'total_voters': 0
        })
        
        ordered_data.append({
            'no': idx,
            'barangay': barangay,
            'total_bhw': data.get('total_bhw', 0),
            'total_voters': data.get('total_voters', 0)
        })
        
        total_bhw += data.get('total_bhw', 0)
        total_voters += data.get('total_voters', 0)
    
    return render_template(
        'reports/print_bhw_summary.html',
        barangay_data=ordered_data,
        total_bhw=total_bhw,
        total_voters=total_voters,
        current_date=datetime.now().strftime('%B %d, %Y')
    )

@reports_bp.route('/reports/print_tanod_summary')
@login_required
def print_tanod_summary():
    # Query for Tanod counts
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(DISTINCT CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN v.TANOD_NAME END) as total_tanod,
        COUNT(CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN 1 END) as total_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    tanod_data = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_tanod = 0
    total_voters = 0
    
    for idx, barangay in enumerate(BARANGAYS, 1):
        data = tanod_data.get(barangay, {
            'total_tanod': 0,
            'total_voters': 0
        })
        
        ordered_data.append({
            'no': idx,
            'barangay': barangay,
            'total_tanod': data.get('total_tanod', 0),
            'total_voters': data.get('total_voters', 0)
        })
        
        total_tanod += data.get('total_tanod', 0)
        total_voters += data.get('total_voters', 0)
    
    return render_template(
        'reports/print_tanod_summary.html',
        barangay_data=ordered_data,
        total_tanod=total_tanod,
        total_voters=total_voters,
        current_date=datetime.now().strftime('%B %d, %Y')
    )

@reports_bp.route('/reports/export_barangay_list/<barangay>')
@login_required
def export_barangay_list(barangay):
    # Query to get the voter data for the specific barangay
    query = """
    SELECT 
        (@row_number:=@row_number + 1) as NO,
        VOTERS_NAME,
        BIRTHDATE,
        PRECINCT_NO,
        BARANGAY,
        SITIO,
        RICE_BENEFICIARY_1,
        RICE_BENEFICIARY_HEAD_2,
        BARANGAY_LEADER_3,
        BHW_4,
        TANOD_5,
        LEVEL_1,
        LEVEL_2,
        LEVEL_3,
        REMARKS,
        RBH_NAME,
        BL_NAME,
        BHW_NAME,
        TANOD_NAME
    FROM voters_record, (SELECT @row_number:=0) r
    WHERE BARANGAY = %s
    ORDER BY VOTERS_NAME
    """
    results = execute_query(query, (barangay,))
    
    # Create Excel file in memory
    output = io.BytesIO()
    
    # Create ExcelWriter object with xlsxwriter engine
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        # Convert results to DataFrame
        df = pd.DataFrame(results)
        
        # Write the DataFrame without headers first
        df.to_excel(writer, sheet_name='Voter List', index=False, header=False, startrow=3)
        
        # Get workbook and worksheet objects
        workbook = writer.book
        worksheet = writer.sheets['Voter List']
        
        # Define formats
        header_format = workbook.add_format({
            'bold': True,
            'border': 1,
            'align': 'center',
            'valign': 'vcenter',
            'text_wrap': True
        })
        
        cell_format = workbook.add_format({
            'border': 1,
            'align': 'center',
            'valign': 'vcenter'
        })
        
        # Write the multi-level headers
        # First row - Main headers
        worksheet.merge_range('A1:A3', 'NO.', header_format)
        worksheet.merge_range('B1:B3', "VOTER'S NAME", header_format)
        worksheet.merge_range('C1:C3', 'BIRTHDATE', header_format)
        worksheet.merge_range('D1:D3', 'PRECINCT NO.', header_format)
        worksheet.merge_range('E1:E3', 'BARANGAY', header_format)
        worksheet.merge_range('F1:F3', 'SITIO', header_format)
        worksheet.merge_range('G1:G3', 'RICE BENEFICIARY', header_format)
        
        # Category of Leaders section
        worksheet.merge_range('H1:K1', 'CATEGORY OF LEADERS', header_format)
        worksheet.write('H2', 'RICE BENEFICIARY HEAD', header_format)
        worksheet.write('I2', 'BARANGAY LEADER', header_format)
        worksheet.write('J2', 'BHW', header_format)
        worksheet.write('K2', 'TANOD', header_format)
        worksheet.write('H3', '1', header_format)
        worksheet.write('I3', '2', header_format)
        worksheet.write('J3', '3', header_format)
        worksheet.write('K3', '4', header_format)
        
        # Level section
        worksheet.merge_range('L1:N2', 'LEVEL', header_format)
        worksheet.write('L3', '1', header_format)
        worksheet.write('M3', '2', header_format)
        worksheet.write('N3', '3', header_format)
        
        # Remaining headers
        worksheet.merge_range('O1:O3', 'REMARKS', header_format)
        worksheet.merge_range('P1:P3', 'RBH NAME', header_format)
        worksheet.merge_range('Q1:Q3', 'BL NAME', header_format)
        worksheet.merge_range('R1:R3', 'BHW NAME', header_format)
        worksheet.merge_range('S1:S3', 'TANOD NAME', header_format)
        
        # Set column widths
        worksheet.set_column('A:A', 5)   # NO.
        worksheet.set_column('B:B', 25)  # VOTER'S NAME
        worksheet.set_column('C:C', 12)  # BIRTHDATE
        worksheet.set_column('D:D', 10)  # PRECINCT NO.
        worksheet.set_column('E:E', 15)  # BARANGAY
        worksheet.set_column('F:F', 12)  # SITIO
        worksheet.set_column('G:K', 8)   # Categories
        worksheet.set_column('L:N', 8)   # Levels
        worksheet.set_column('O:O', 15)  # REMARKS
        worksheet.set_column('P:S', 20)  # Names
        
        # Convert boolean columns to checkmarks in the data
        boolean_columns = [6, 7, 8, 9, 10, 11, 12, 13]  # Column indices for boolean fields
        for row in range(len(df)):
            for col in boolean_columns:
                value = df.iloc[row, col]
                worksheet.write(row + 3, col, '✓' if value == '1' else '', cell_format)
        
        # Format all other cells
        for row in range(len(df)):
            for col in range(len(df.columns)):
                if col not in boolean_columns:
                    worksheet.write(row + 3, col, df.iloc[row, col], cell_format)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    download_name = f'voter_list_{barangay}_{timestamp}.xlsx'
    
    # Prepare the response
    output.seek(0)
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=download_name
    )

@reports_bp.route('/reports/duplicate_leaders')
@login_required
def duplicate_leaders():
    # Query to find leaders with duplicates (containing '/')
    query = """
    SELECT 
        v.BARANGAY,
        v.BL_NAME,
        COUNT(*) as voter_count
    FROM voters_record v
    WHERE v.BL_NAME LIKE '%/%'
    AND v.BL_NAME IS NOT NULL 
    AND v.BL_NAME != ''
    GROUP BY v.BARANGAY, v.BL_NAME
    ORDER BY v.BARANGAY, v.BL_NAME
    """
    results = execute_query(query)
    
    # Organize data by barangay
    barangay_data = {}
    total_duplicates = 0
    
    for row in results:
        barangay = row['BARANGAY']
        if barangay not in barangay_data:
            barangay_data[barangay] = {
                'leaders': [],
                'total_voters': 0
            }
        
        # Split the leaders and remove duplicates
        leaders = [l.strip() for l in row['BL_NAME'].split('/')]
        unique_leaders = list(dict.fromkeys(leaders))  # preserve order while removing duplicates
        
        barangay_data[barangay]['leaders'].append({
            'original': row['BL_NAME'],
            'split_leaders': unique_leaders,
            'voter_count': row['voter_count']
        })
        barangay_data[barangay]['total_voters'] += row['voter_count']
        total_duplicates += len(leaders) - len(unique_leaders)
    
    # Create ordered data using BARANGAYS constant
    ordered_data = {}
    for barangay in BARANGAYS:
        if barangay in barangay_data:
            ordered_data[barangay] = barangay_data[barangay]
    
    return render_template(
        'reports/duplicate_leaders.html',
        barangay_data=ordered_data,
        total_duplicates=total_duplicates
    )

@reports_bp.route('/reports/leader_list')
@reports_bp.route('/reports/leader_list/<barangay>')
@login_required
def leader_list(barangay=None):
    # Base query
    base_query = """
    SELECT 
        BL_NAME as leader_name,
        COUNT(*) as voter_count,
        GROUP_CONCAT(DISTINCT BARANGAY) as barangays
    FROM voters_record 
    WHERE BL_NAME IS NOT NULL 
    AND BL_NAME != ''
    """
    
    # Add barangay filter if specified
    if barangay:
        base_query += " AND BARANGAY = %s"
        base_query += " GROUP BY BL_NAME ORDER BY BL_NAME"
        results = execute_query(base_query, (barangay,))
    else:
        base_query += " GROUP BY BL_NAME ORDER BY BL_NAME"
        results = execute_query(base_query)
    
    # Format the data
    numbered_results = []
    total_voters = 0
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'LEADER': result['leader_name'],
            'NO_OF_VOTERS': result['voter_count'],
            'BARANGAYS': result['barangays']
        })
        total_voters += result['voter_count']

    return render_template(
        'reports/leader_list.html',
        leaders=numbered_results,
        total_voters=total_voters,
        total_leaders=len(results),
        selected_barangay=barangay,
        barangays=BARANGAYS
    )

@reports_bp.route('/reports/voters_list')
@reports_bp.route('/reports/voters_list/<barangay>')
@login_required
def voters_list(barangay=None):
    # Get the date parameter from request
    selected_date = request.args.get('date')
    
    # Base query
    base_query = """
    SELECT 
        NO,
        VOTERS_NAME,
        BARANGAY,
        BL_NAME as leader_name,
        PRECINCT_NO,
        SITIO,
        updated_at
    FROM voters_record 
    WHERE BL_NAME IS NOT NULL 
    AND BL_NAME != ''
    """
    
    # Add date filter if specified - show all data up to and including the selected date
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            base_query += """ AND (
                updated_at IS NULL 
                OR updated_at < %s
            )"""
            params = [next_day]
        except ValueError:
            # Invalid date format
            flash("Invalid date format. Using all records instead.", "warning")
            params = []
    else:
        params = []
    
    # Add barangay filter if specified
    if barangay:
        base_query += " AND BARANGAY = %s"
        params.append(barangay)
    
    # Add ordering
    if barangay:
        base_query += " ORDER BY VOTERS_NAME"
    else:
        base_query += " ORDER BY BARANGAY, VOTERS_NAME"
    
    # Execute query with parameters
    results = execute_query(base_query, tuple(params) if params else None)
    
    # Format the data
    numbered_results = []
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'RECORD_NO': result['NO'],
            'VOTERS_NAME': result['VOTERS_NAME'],
            'BARANGAY': result['BARANGAY'],
            'LEADER': result['leader_name'],
            'PRECINCT_NO': result['PRECINCT_NO'],
            'SITIO': result['SITIO']
        })

    return render_template(
        'reports/voters_list.html',
        voters=numbered_results,
        total_voters=len(results),
        selected_barangay=barangay,
        barangays=BARANGAYS,
        selected_date=selected_date,
        now=datetime.now()
    )

@reports_bp.route('/reports/failed_updates')
@login_required
def failed_updates():
    # Query to get failed updates count by barangay
    query = """
    SELECT 
        JSON_EXTRACT(attempted_update, '$.BARANGAY') as barangay,
        COUNT(*) as count
    FROM failed_updates
    GROUP BY JSON_EXTRACT(attempted_update, '$.BARANGAY')
    """
    results = execute_query(query)
    
    # Format the data
    barangay_counts = {r['barangay'].strip('"'): r['count'] for r in results}
    
    # Create list of all barangays with their counts
    barangays = []
    for brgy in BARANGAYS:
        barangays.append({
            'name': brgy,
            'count': barangay_counts.get(brgy, 0)
        })
    
    return render_template(
        'reports/failed_updates.html',
        barangays=barangays,
        total_failures=sum(barangay_counts.values())
    )

@reports_bp.route('/reports/failed_updates/<barangay>')
@login_required
def failed_updates_barangay(barangay):
    query = """
    SELECT 
        id,
        attempted_name,
        attempted_update,
        reason,
        timestamp
    FROM failed_updates
    WHERE JSON_EXTRACT(attempted_update, '$.BARANGAY') = %s
    ORDER BY timestamp DESC
    """
    results = execute_query(query, (barangay,))
    
    # Format the data
    formatted_results = []
    for result in results:
        update_details = result['attempted_update']
        try:
            update_dict = json.loads(update_details)
            display_dict = update_dict.copy()
            display_dict.pop('VOTERS_NAME', None)
            display_dict.pop('PRECINCT_NO', None)
            formatted_details = json.dumps(display_dict, indent=2)
        except:
            formatted_details = update_details
        
        formatted_results.append({
            'id': result['id'],
            'attempted_name': result['attempted_name'],
            'update_details': formatted_details,
            'attempted_update': update_details,
            'reason': result['reason'],
            'timestamp': result['timestamp']
        })

    return render_template(
        'reports/failed_updates_barangay.html',
        barangay=barangay,
        failed_updates=formatted_results,
        total_failures=len(results)
    )

@reports_bp.route('/reports/failed_updates/delete/<int:id>', methods=['POST'])
@login_required
def delete_failed_update(id):
    # Get the barangay before deleting
    query = "SELECT JSON_EXTRACT(attempted_update, '$.BARANGAY') as barangay FROM failed_updates WHERE id = %s"
    result = execute_query(query, (id,))
    barangay = result[0]['barangay'].strip('"') if result else None
    
    try:
        # Delete the failed update record
        query = "DELETE FROM failed_updates WHERE id = %s"
        execute_query(query, (id,))
        flash('Failed update record deleted successfully.', 'success')
    except Exception as e:
        flash('Error deleting failed update record.', 'error')
    
    # Redirect back to the barangay page
    if barangay:
        return redirect(url_for('reports.failed_updates_barangay', barangay=barangay))
    return redirect(url_for('reports.failed_updates'))

@reports_bp.route('/reports/bl_leaders/export/<barangay>')
@login_required
def export_bl_leaders(barangay):
    # Get the date parameter from request
    selected_date = request.args.get('date')
    
    # Base query
    base_query = """
    SELECT 
        BL_NAME as LEADER,
        COUNT(*) as NO_OF_VOTERS
    FROM voters_record 
    WHERE BL_NAME IS NOT NULL 
    AND BL_NAME != ''
    AND BARANGAY = %s
    """
    
    params = [barangay]
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            base_query += """ AND (
                updated_at IS NULL 
                OR updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add grouping and ordering
    base_query += " GROUP BY BL_NAME ORDER BY BL_NAME"
    
    # Execute query
    results = execute_query(base_query, tuple(params))
    
    # Format the data
    formatted_data = []
    for i, result in enumerate(results, 1):
        formatted_data.append({
            'NO.': i,
            'LEADER': result['LEADER'],
            'NO. OF VOTERS': result['NO_OF_VOTERS']
        })
    
    # Format the selected date for title if provided
    date_title = ""
    if selected_date:
        try:
            formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
            date_title = f" (As of {formatted_date})"
        except ValueError:
            pass
    
    # Convert to DataFrame
    df = pd.DataFrame(formatted_data)
    
    # Create Excel file in memory
    output = io.BytesIO()
    
    # Create ExcelWriter object
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        # Write DataFrame to Excel
        df.to_excel(writer, sheet_name='Leaders List', index=False)
        
        # Get workbook and worksheet objects
        workbook = writer.book
        worksheet = writer.sheets['Leaders List']
        
        # Add formats
        header_format = workbook.add_format({
            'bold': True,
            'border': 1,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#f0f0f0'
        })
        
        cell_format = workbook.add_format({
            'border': 1,
            'align': 'center',
            'valign': 'vcenter'
        })
        
        # Set column widths
        worksheet.set_column('A:A', 8)   # NO.
        worksheet.set_column('B:B', 40)  # LEADER
        worksheet.set_column('C:C', 15)  # NO. OF VOTERS
        
        # Format headers
        for col_num, value in enumerate(df.columns.values):
            worksheet.write(0, col_num, value, header_format)
        
        # Format cells
        for row_num in range(len(df)):
            for col_num in range(len(df.columns)):
                worksheet.write(row_num + 1, col_num, df.iloc[row_num, col_num], cell_format)
        
        # Add title
        title_format = workbook.add_format({
            'bold': True,
            'font_size': 14,
            'align': 'center',
            'valign': 'vcenter'
        })
        worksheet.merge_range('A1:C1', f'BARANGAY {barangay} - LEADERS LIST{date_title}', title_format)
        
        # Move the data down one row to accommodate the title
        worksheet.write_row('A2', df.columns, header_format)
        for row_num in range(len(df)):
            worksheet.write_row(row_num + 2, 0, df.iloc[row_num], cell_format)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    download_name = f'leaders_list_{barangay}_{timestamp}.xlsx'
    
    # Prepare the response
    output.seek(0)
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=download_name
    )

@reports_bp.route('/reports/print_rbh_consolidated')
@login_required
def print_rbh_consolidated():
    # Get the date parameter
    selected_date = request.args.get('date')
    
    # Query for RBH counts with total voters under each RBH
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(DISTINCT CASE WHEN v.RBH_NAME IS NOT NULL AND v.RBH_NAME != '' THEN v.RBH_NAME END) as total_rbh,
        COUNT(CASE WHEN v.RBH_NAME IS NOT NULL AND v.RBH_NAME != '' THEN 1 END) as total_listed,
        COUNT(*) as total_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Create dictionaries for lookups
    barangay_data = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_trv = 0
    total_listed = 0
    total_rbh = 0
    
    for barangay in BARANGAYS:
        data = barangay_data.get(barangay, {
            'total_voters': 0,
            'total_listed': 0,
            'total_rbh': 0
        })
        
        trv = data.get('total_voters', 0)
        listed = data.get('total_listed', 0)
        percentage = (listed / trv * 100) if trv > 0 else 0
        
        ordered_data.append({
            'name': barangay,
            'trv': trv,
            'total_listed': listed,
            'total_rbh': data.get('total_rbh', 0),
            'percentage': round(percentage, 1)
        })
        
        total_trv += trv
        total_listed += listed
        total_rbh += data.get('total_rbh', 0)
    
    # Calculate system-wide percentage
    total_percentage = (total_listed / total_trv * 100) if total_trv > 0 else 0
    
    # Format the selected date for display
    formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
    
    return render_template(
        'reports/print_rbh_consolidated.html',
        barangay_data=ordered_data,
        totals={
            'trv': total_trv,
            'total_listed': total_listed,
            'total_rbh': total_rbh,
            'percentage': round(total_percentage, 1)
        },
        selected_date=formatted_date,
        current_date=datetime.now().strftime('%B %d, %Y')
    ) 

@reports_bp.route('/reports/print_overall_bhw_tanod')
@login_required
def print_overall_bhw_tanod():
    # Get the date parameter
    selected_date = request.args.get('date')
    
    # Base query for overall barangay statistics including BHW and TANOD members
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(*) as total_voters,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as total_listed,
        COUNT(CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN 1 END) as total_listed_bhw,
        COUNT(CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN 1 END) as total_listed_tanod,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as total_leaders,
        COUNT(DISTINCT CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN v.BHW_NAME END) as total_bhw,
        COUNT(DISTINCT CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN v.TANOD_NAME END) as total_tanod
    FROM voters_record v
    WHERE 1=1
    """
    
    params = []
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            query += """ AND (
                v.updated_at IS NULL 
                OR v.updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add group by
    query += " GROUP BY v.BARANGAY"
    
    # Execute query
    results = execute_query(query, tuple(params) if params else None)
    
    # Convert results to dictionary for easy lookup
    barangay_data_dict = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_trv = 0
    total_listed = 0
    total_listed_bhw = 0
    total_listed_tanod = 0
    total_leaders = 0
    total_bhw = 0
    total_tanod = 0
    
    for barangay in BARANGAYS:
        data = barangay_data_dict.get(barangay, {
            'total_voters': 0,
            'total_listed': 0,
            'total_listed_bhw': 0,
            'total_listed_tanod': 0,
            'total_leaders': 0,
            'total_bhw': 0,
            'total_tanod': 0
        })
        
        trv = data.get('total_voters', 0)
        listed = data.get('total_listed', 0)
        listed_bhw = data.get('total_listed_bhw', 0)
        listed_tanod = data.get('total_listed_tanod', 0)
        leaders = data.get('total_leaders', 0)
        bhw = data.get('total_bhw', 0)
        tanod = data.get('total_tanod', 0)
        percentage = (listed / trv * 100) if trv > 0 else 0
        
        ordered_data.append({
            'name': barangay,
            'trv': trv,
            'total_listed': listed,
            'total_listed_bhw': listed_bhw,
            'total_listed_tanod': listed_tanod,
            'total_leaders': leaders,
            'total_bhw': bhw,
            'total_tanod': tanod,
            'percentage': round(percentage, 1)
        })
        
        total_trv += trv
        total_listed += listed
        total_listed_bhw += listed_bhw
        total_listed_tanod += listed_tanod
        total_leaders += leaders
        total_bhw += bhw
        total_tanod += tanod
    
    # Calculate system-wide percentage
    total_percentage = (total_listed / total_trv * 100) if total_trv > 0 else 0
    
    # Format the selected date for display
    formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y') if selected_date else datetime.now().strftime('%B %d, %Y')
    
    return render_template(
        'reports/print_overall_bhw_tanod.html',
        barangay_data=ordered_data,
        totals={
            'trv': total_trv,
            'total_listed': total_listed,
            'total_listed_bhw': total_listed_bhw,
            'total_listed_tanod': total_listed_tanod,
            'total_leaders': total_leaders,
            'total_bhw': total_bhw,
            'total_tanod': total_tanod,
            'percentage': round(total_percentage, 1)
        },
        current_date=formatted_date
    )

@reports_bp.route('/reports/print_consolidated_leaders')
@login_required
def print_consolidated_leaders():
    # Query for all leaders (BL, BHW, TANOD) by barangay
    query = """
    SELECT 
        v.BARANGAY,
        GROUP_CONCAT(DISTINCT v.BL_NAME) as bl_names,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as total_bl,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as total_bl_voters,
        GROUP_CONCAT(DISTINCT v.BHW_NAME) as bhw_names,
        COUNT(DISTINCT CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN v.BHW_NAME END) as total_bhw,
        COUNT(CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN 1 END) as total_bhw_voters,
        GROUP_CONCAT(DISTINCT v.TANOD_NAME) as tanod_names,
        COUNT(DISTINCT CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN v.TANOD_NAME END) as total_tanod,
        COUNT(CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN 1 END) as total_tanod_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Convert results to dictionary for easy lookup
    barangay_data_dict = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_bl = 0
    total_bl_voters = 0
    total_bhw = 0
    total_bhw_voters = 0
    total_tanod = 0
    total_tanod_voters = 0
    
    for barangay in BARANGAYS:
        data = barangay_data_dict.get(barangay, {
            'bl_names': '',
            'total_bl': 0,
            'total_bl_voters': 0,
            'bhw_names': '',
            'total_bhw': 0,
            'total_bhw_voters': 0,
            'tanod_names': '',
            'total_tanod': 0,
            'total_tanod_voters': 0
        })
        
        # Process BL names
        bl_names = [name.strip() for name in data.get('bl_names', '').split(',')] if data.get('bl_names') else []
        bl_names = [name for name in bl_names if name]  # Remove empty strings
        
        # Process BHW names
        bhw_names = [name.strip() for name in data.get('bhw_names', '').split(',')] if data.get('bhw_names') else []
        bhw_names = [name for name in bhw_names if name]
        
        # Process TANOD names
        tanod_names = [name.strip() for name in data.get('tanod_names', '').split(',')] if data.get('tanod_names') else []
        tanod_names = [name for name in tanod_names if name]
        
        ordered_data.append({
            'name': barangay,
            'bl_names': bl_names,
            'total_bl': data.get('total_bl', 0),
            'total_bl_voters': data.get('total_bl_voters', 0),
            'bhw_names': bhw_names,
            'total_bhw': data.get('total_bhw', 0),
            'total_bhw_voters': data.get('total_bhw_voters', 0),
            'tanod_names': tanod_names,
            'total_tanod': data.get('total_tanod', 0),
            'total_tanod_voters': data.get('total_tanod_voters', 0)
        })
        
        total_bl += data.get('total_bl', 0)
        total_bl_voters += data.get('total_bl_voters', 0)
        total_bhw += data.get('total_bhw', 0)
        total_bhw_voters += data.get('total_bhw_voters', 0)
        total_tanod += data.get('total_tanod', 0)
        total_tanod_voters += data.get('total_tanod_voters', 0)
    
    return render_template(
        'reports/print_consolidated_leaders.html',
        barangay_data=ordered_data,
        totals={
            'total_bl': total_bl,
            'total_bl_voters': total_bl_voters,
            'total_bhw': total_bhw,
            'total_bhw_voters': total_bhw_voters,
            'total_tanod': total_tanod,
            'total_tanod_voters': total_tanod_voters
        },
        current_date=datetime.now().strftime('%B %d, %Y')
    )

@reports_bp.route('/reports/combined_totals')
@login_required
def combined_totals():
    try:
        # Query for all totals by barangay
        query = """
        SELECT 
            v.BARANGAY,
            COUNT(*) as total_voters,
            COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as bl_count,
            COUNT(CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN 1 END) as bhw_count,
            COUNT(CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN 1 END) as tanod_count,
            COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as unique_bl,
            COUNT(DISTINCT CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN v.BHW_NAME END) as unique_bhw,
            COUNT(DISTINCT CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN v.TANOD_NAME END) as unique_tanod
        FROM voters_record v
        GROUP BY v.BARANGAY
        """
        results = execute_query(query) or []
        
        # Query to get all members and their leaders
        members_query = """
        WITH member_data AS (
            -- Get all voters with their BL assignments
            SELECT DISTINCT
                BARANGAY,
                VOTERS_NAME,
                PRECINCT_NO,
                SITIO,
                BL_NAME as leader_name,
                'BL' as leader_type,
                CASE WHEN VOTERS_NAME = BL_NAME THEN 1 ELSE 0 END as is_leader
            FROM voters_record 
            WHERE BL_NAME IS NOT NULL AND BL_NAME != ''
            
            UNION ALL
            
            -- Get all voters with their BHW assignments
            SELECT DISTINCT
                BARANGAY,
                VOTERS_NAME,
                PRECINCT_NO,
                SITIO,
                BHW_NAME as leader_name,
                'BHW' as leader_type,
                CASE WHEN VOTERS_NAME = BHW_NAME THEN 1 ELSE 0 END as is_leader
            FROM voters_record 
            WHERE BHW_NAME IS NOT NULL AND BHW_NAME != ''
            
            UNION ALL
            
            -- Get all voters with their TANOD assignments
            SELECT DISTINCT
                BARANGAY,
                VOTERS_NAME,
                PRECINCT_NO,
                SITIO,
                TANOD_NAME as leader_name,
                'TANOD' as leader_type,
                CASE WHEN VOTERS_NAME = TANOD_NAME THEN 1 ELSE 0 END as is_leader
            FROM voters_record 
            WHERE TANOD_NAME IS NOT NULL AND TANOD_NAME != ''
        )
        SELECT DISTINCT
            BARANGAY,
            VOTERS_NAME,
            PRECINCT_NO,
            SITIO,
            leader_name,
            leader_type,
            is_leader
        FROM member_data
        WHERE VOTERS_NAME IS NOT NULL AND VOTERS_NAME != ''
        ORDER BY 
            BARANGAY,
            is_leader DESC,
            leader_type,
            leader_name,
            VOTERS_NAME
        """
        members_results = execute_query(members_query) or []
        
        # Group members by barangay
        members_by_barangay = {}
        for member in members_results:
            barangay = member.get('BARANGAY')
            if not barangay:
                continue
                
            if barangay not in members_by_barangay:
                members_by_barangay[barangay] = []
            
            voter_name = member.get('VOTERS_NAME', '')
            is_leader = member.get('is_leader') == 1
            leader_type = member.get('leader_type')
            
            # Find existing member entry
            existing_member = next(
                (m for m in members_by_barangay[barangay] if m['voter_name'] == voter_name),
                None
            )
            
            if existing_member:
                # Update existing member's categories
                if is_leader:
                    if leader_type not in existing_member['categories']:
                        existing_member['categories'].append(leader_type)
                elif leader_type not in existing_member['categories']:
                    existing_member['leader_name'] = member.get('leader_name', '')
            else:
                # Create new member entry
                member_entry = {
                    'voter_name': voter_name,
                    'precinct_no': member.get('PRECINCT_NO', ''),
                    'sitio': member.get('SITIO', ''),
                    'categories': [leader_type] if is_leader else ['MEMBER'],
                    'leader_name': '' if is_leader else member.get('leader_name', '')
                }
                members_by_barangay[barangay].append(member_entry)
        
        # Convert results to dictionary for easy lookup
        barangay_data_dict = {row['BARANGAY']: row for row in results if row.get('BARANGAY')}
        
        # Create ordered data using BARANGAYS constant
        ordered_data = []
        total_voters = 0
        total_bl = 0
        total_bhw = 0
        total_tanod = 0
        total_unique_bl = 0
        total_unique_bhw = 0
        total_unique_tanod = 0
        
        for barangay in BARANGAYS:
            data = barangay_data_dict.get(barangay, {
                'total_voters': 0,
                'bl_count': 0,
                'bhw_count': 0,
                'tanod_count': 0,
                'unique_bl': 0,
                'unique_bhw': 0,
                'unique_tanod': 0
            })
            
            # Calculate combined total for this barangay
            combined_total = (
                int(data.get('bl_count', 0)) + 
                int(data.get('bhw_count', 0)) + 
                int(data.get('tanod_count', 0))
            )
            
            # Calculate combined unique leaders for this barangay
            combined_unique = (
                int(data.get('unique_bl', 0)) + 
                int(data.get('unique_bhw', 0)) + 
                int(data.get('unique_tanod', 0))
            )
            
            # Get members for this barangay
            barangay_members = members_by_barangay.get(barangay, [])
            
            ordered_data.append({
                'name': barangay,
                'total_voters': int(data.get('total_voters', 0)),
                'bl_count': int(data.get('bl_count', 0)),
                'bhw_count': int(data.get('bhw_count', 0)),
                'tanod_count': int(data.get('tanod_count', 0)),
                'unique_bl': int(data.get('unique_bl', 0)),
                'unique_bhw': int(data.get('unique_bhw', 0)),
                'unique_tanod': int(data.get('unique_tanod', 0)),
                'combined_total': combined_total,
                'combined_unique': combined_unique,
                'members': barangay_members
            })
            
            total_voters += int(data.get('total_voters', 0))
            total_bl += int(data.get('bl_count', 0))
            total_bhw += int(data.get('bhw_count', 0))
            total_tanod += int(data.get('tanod_count', 0))
            total_unique_bl += int(data.get('unique_bl', 0))
            total_unique_bhw += int(data.get('unique_bhw', 0))
            total_unique_tanod += int(data.get('unique_tanod', 0))
        
        return render_template(
            'reports/combined_totals.html',
            barangay_data=ordered_data,
            totals={
                'total_voters': total_voters,
                'total_bl': total_bl,
                'total_bhw': total_bhw,
                'total_tanod': total_tanod,
                'total_unique_bl': total_unique_bl,
                'total_unique_bhw': total_unique_bhw,
                'total_unique_tanod': total_unique_tanod,
                'combined_total': total_bl + total_bhw + total_tanod,
                'combined_unique': total_unique_bl + total_unique_bhw + total_unique_tanod
            },
            current_date=datetime.now().strftime('%B %d, %Y')
        )
    except Exception as e:
        # Log the error for debugging
        print(f"Error in combined_totals: {str(e)}")
        flash('An error occurred while loading the data. Please try again.', 'error')
        return redirect(url_for('reports.reports_dashboard'))

@reports_bp.route('/reports/daily_totals')
@login_required
def daily_totals():
    # Get the date parameter from request
    selected_date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    format_type = request.args.get('format', 'html')
    
    # First get total registered voters for each barangay (TRV)
    trv_query = """
    SELECT 
        BARANGAY,
        COUNT(*) as total_registered_voters
    FROM voters_record
    GROUP BY BARANGAY
    """
    trv_results = execute_query(trv_query)
    trv_dict = {row['BARANGAY']: row['total_registered_voters'] for row in trv_results}
    
    # Get the total members (voters under each category) and total leaders
    totals_query = """
    SELECT 
        'Overall' as type,
        COUNT(CASE WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN 1 END) as total_bl_members,
        COUNT(CASE WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN 1 END) as total_bhw_members,
        COUNT(CASE WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN 1 END) as total_tanod_members,
        COUNT(DISTINCT CASE WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN BL_NAME END) as total_bl_leaders,
        COUNT(DISTINCT CASE WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN BHW_NAME END) as total_bhw_leaders,
        COUNT(DISTINCT CASE WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN TANOD_NAME END) as total_tanod_leaders
    FROM voters_record
    """
    overall_totals = execute_query(totals_query)[0]
    
    # Query for all totals by barangay for the selected date
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(*) as total_voters,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as bl_count,
        COUNT(CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN 1 END) as bhw_count,
        COUNT(CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN 1 END) as tanod_count,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as unique_bl,
        COUNT(DISTINCT CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN v.BHW_NAME END) as unique_bhw,
        COUNT(DISTINCT CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN v.TANOD_NAME END) as unique_tanod
    FROM voters_record v
    WHERE DATE(v.updated_at) = STR_TO_DATE(%s, '%Y-%m-%d')
    GROUP BY v.BARANGAY
    """
    results = execute_query(query, (selected_date,))
    
    # Convert results to dictionary for easy lookup
    barangay_data_dict = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_voters = 0
    total_trv = 0
    
    for barangay in BARANGAYS:
        trv = trv_dict.get(barangay, 0)
        data = barangay_data_dict.get(barangay, {
            'total_voters': 0,
            'bl_count': 0,
            'bhw_count': 0,
            'tanod_count': 0,
            'unique_bl': 0,
            'unique_bhw': 0,
            'unique_tanod': 0
        })
        
        # Calculate combined total for this barangay
        combined_total = (data.get('bl_count', 0) + 
                        data.get('bhw_count', 0) + 
                        data.get('tanod_count', 0))
        
        # Calculate combined unique leaders for this barangay
        combined_unique = (data.get('unique_bl', 0) + 
                         data.get('unique_bhw', 0) + 
                         data.get('unique_tanod', 0))
        
        ordered_data.append({
            'name': barangay,
            'trv': trv,
            'total_voters': data.get('total_voters', 0),
            'bl_count': data.get('bl_count', 0),
            'bhw_count': data.get('bhw_count', 0),
            'tanod_count': data.get('tanod_count', 0),
            'unique_bl': data.get('unique_bl', 0),
            'unique_bhw': data.get('unique_bhw', 0),
            'unique_tanod': data.get('unique_tanod', 0),
            'combined_total': combined_total,
            'combined_unique': combined_unique
        })
        
        total_voters += data.get('total_voters', 0)
        total_trv += trv
    
    # Format the selected date for display
    formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
    
    # Prepare the response data
    response_data = {
        'barangay_data': ordered_data,
        'totals': {
            'total_voters': total_voters,
            'total_trv': total_trv,
            # Members totals
            'total_bl': overall_totals['total_bl_members'],
            'total_bhw': overall_totals['total_bhw_members'],
            'total_tanod': overall_totals['total_tanod_members'],
            'combined_total': overall_totals['total_bl_members'] + overall_totals['total_bhw_members'] + overall_totals['total_tanod_members'],
            # Leaders totals
            'total_unique_bl': overall_totals['total_bl_leaders'],
            'total_unique_bhw': overall_totals['total_bhw_leaders'],
            'total_unique_tanod': overall_totals['total_tanod_leaders'],
            'combined_unique': overall_totals['total_bl_leaders'] + overall_totals['total_bhw_leaders'] + overall_totals['total_tanod_leaders']
        },
        'selected_date': selected_date,
        'formatted_date': formatted_date
    }
    
    # Return JSON if requested
    if format_type == 'json':
        return jsonify(response_data)
    
    # Otherwise return the HTML template
    return render_template(
        'reports/daily_totals.html',
        barangay_data=ordered_data,
        totals=response_data['totals'],
        selected_date=selected_date,
        formatted_date=formatted_date
    )

@reports_bp.route('/reports/bhw_all')
@login_required
def bhw_all():
    # Get the date parameter from request
    selected_date = request.args.get('date')
    # Get the barangay parameter from request
    selected_barangay = request.args.get('barangay')
    
    # Base query
    base_query = """
    SELECT 
        BHW_NAME,
        BARANGAY,
        COUNT(*) as NO_OF_VOTERS
    FROM voters_record 
    WHERE BHW_NAME IS NOT NULL 
    AND BHW_NAME != ''
    """
    
    params = []
    
    # Add barangay filter if specified
    if selected_barangay:
        base_query += " AND BARANGAY = %s"
        params.append(selected_barangay)
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            base_query += """ AND (
                updated_at IS NULL 
                OR updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add grouping and ordering
    base_query += " GROUP BY BHW_NAME, BARANGAY ORDER BY BARANGAY, BHW_NAME"
    
    # Execute query
    results = execute_query(base_query, tuple(params) if params else None)
    
    # Format the data
    numbered_results = []
    total_voters = 0
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'BHW_NAME': result['BHW_NAME'],
            'BARANGAY': result['BARANGAY'],
            'NO_OF_VOTERS': result['NO_OF_VOTERS']
        })
        total_voters += result['NO_OF_VOTERS']

    # Format the selected date for display if provided
    formatted_date = None
    if selected_date:
        try:
            formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
        except ValueError:
            pass

    return render_template(
        'reports/bhw_all.html',
        bhw_list=numbered_results,
        total_bhw=len(results),
        total_voters=total_voters,
        selected_date=selected_date,
        formatted_date=formatted_date,
        today_date=datetime.now().strftime('%Y-%m-%d'),
        barangays=BARANGAYS,
        selected_barangay=selected_barangay
    )

@reports_bp.route('/reports/export_member_names/<barangay>')
@login_required
def export_member_names(barangay):
    try:
        # Query to get all members for the specified barangay
        query = """
        WITH member_data AS (
            -- Get all voters with their BL assignments
            SELECT DISTINCT
                VOTERS_NAME
            FROM voters_record 
            WHERE BARANGAY = %s
                AND (
                    (BL_NAME IS NOT NULL AND BL_NAME != '')
                    OR (BHW_NAME IS NOT NULL AND BHW_NAME != '')
                    OR (TANOD_NAME IS NOT NULL AND TANOD_NAME != '')
                )
            ORDER BY VOTERS_NAME
        )
        SELECT DISTINCT VOTERS_NAME
        FROM member_data
        """
        
        results = execute_query(query, (barangay,))
        
        if not results:
            flash(f'No members found for {barangay}', 'warning')
            return redirect(url_for('reports.combined_totals'))

        # Create Excel file in memory
        output = BytesIO()
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Member Names"
        
        # Add header
        worksheet['A1'] = "Voter Name"
        
        # Add names to the worksheet
        for idx, row in enumerate(results, start=2):
            worksheet[f'A{idx}'] = row['VOTERS_NAME']
            
        # Auto-adjust column width
        worksheet.column_dimensions['A'].width = max(len(row['VOTERS_NAME']) for row in results) + 5
        
        # Save to memory
        workbook.save(output)
        output.seek(0)
        
        # Create the response with the Excel file
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=f'{barangay}_member_names.xlsx'
        )
        
    except Exception as e:
        print(f"Error in export_member_names: {str(e)}")
        flash('An error occurred while exporting the data. Please try again.', 'error')
        return redirect(url_for('reports.combined_totals'))

@reports_bp.route('/reports/bl_voters_level2/<barangay>/<leader>')
@login_required
def bl_voters_level2(barangay, leader):
    try:
        # Decode the base64 leader name
        leader = unquote(base64.urlsafe_b64decode(leader + '=' * (-len(leader) % 4)).decode())
    except:
        # If decoding fails, use the leader name as-is
        pass

    query = """
    SELECT 
        NO,
        VOTERS_NAME,
        PRECINCT_NO,
        SITIO
    FROM voters_record 
    WHERE BARANGAY = %s
    AND BL_NAME = %s
    AND LEVEL_2 = 1
    AND VOTERS_NAME != %s
    ORDER BY VOTERS_NAME
    """
    results = execute_query(query, (barangay, leader, leader))
    
    # Format the data for JSON response
    voters_list = []
    for i, result in enumerate(results, 1):
        voters_list.append({
            'NO': i,
            'VOTERS_NAME': result['VOTERS_NAME'],
            'PRECINCT_NO': result['PRECINCT_NO'],
            'SITIO': result['SITIO'] or ''
        })

    # Return JSON response
    return jsonify({
        'voters': voters_list,
        'total_voters': len(results),
        'barangay': barangay,
        'leader': leader
    })

@reports_bp.route('/reports/export_consolidated_leaders')
@login_required
def export_consolidated_leaders():
    # Query for all leaders (BL, BHW, TANOD) by barangay
    query = """
    SELECT 
        v.BARANGAY,
        COUNT(DISTINCT CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN v.BL_NAME END) as total_bl,
        COUNT(CASE WHEN v.BL_NAME IS NOT NULL AND v.BL_NAME != '' THEN 1 END) as total_bl_voters,
        COUNT(DISTINCT CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN v.BHW_NAME END) as total_bhw,
        COUNT(CASE WHEN v.BHW_NAME IS NOT NULL AND v.BHW_NAME != '' THEN 1 END) as total_bhw_voters,
        COUNT(DISTINCT CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN v.TANOD_NAME END) as total_tanod,
        COUNT(CASE WHEN v.TANOD_NAME IS NOT NULL AND v.TANOD_NAME != '' THEN 1 END) as total_tanod_voters
    FROM voters_record v
    GROUP BY v.BARANGAY
    ORDER BY v.BARANGAY
    """
    results = execute_query(query)
    
    # Get total voters for each barangay
    total_voters_query = """
    SELECT 
        BARANGAY,
        COUNT(*) as total_voters
    FROM voters_record
    GROUP BY BARANGAY
    """
    total_voters_results = execute_query(total_voters_query)
    total_voters_dict = {row['BARANGAY']: row['total_voters'] for row in total_voters_results}
    
    # Convert results to dictionary for easy lookup
    barangay_data_dict = {row['BARANGAY']: row for row in results}
    
    # Create ordered data using BARANGAYS constant
    ordered_data = []
    total_bl = 0
    total_bl_voters = 0
    total_bhw = 0
    total_bhw_voters = 0
    total_tanod = 0
    total_tanod_voters = 0
    total_trv = 0
    
    for idx, barangay in enumerate(BARANGAYS, 1):
        data = barangay_data_dict.get(barangay, {
            'total_bl': 0,
            'total_bl_voters': 0,
            'total_bhw': 0,
            'total_bhw_voters': 0,
            'total_tanod': 0,
            'total_tanod_voters': 0
        })
        
        trv = total_voters_dict.get(barangay, 0)
        
        ordered_data.append({
            'No.': idx,
            'Barangay': barangay,
            'TRV': trv,
            'BL Leaders': data.get('total_bl', 0),
            'BL Voters': data.get('total_bl_voters', 0),
            'BHW Leaders': data.get('total_bhw', 0),
            'BHW Voters': data.get('total_bhw_voters', 0),
            'Tanod Leaders': data.get('total_tanod', 0),
            'Tanod Voters': data.get('total_tanod_voters', 0)
        })
        
        total_bl += data.get('total_bl', 0)
        total_bl_voters += data.get('total_bl_voters', 0)
        total_bhw += data.get('total_bhw', 0)
        total_bhw_voters += data.get('total_bhw_voters', 0)
        total_tanod += data.get('total_tanod', 0)
        total_tanod_voters += data.get('total_tanod_voters', 0)
        total_trv += trv
    
    # Add totals row
    ordered_data.append({
        'No.': '',
        'Barangay': 'TOTAL',
        'TRV': total_trv,
        'BL Leaders': total_bl,
        'BL Voters': total_bl_voters,
        'BHW Leaders': total_bhw,
        'BHW Voters': total_bhw_voters,
        'Tanod Leaders': total_tanod,
        'Tanod Voters': total_tanod_voters
    })
    
    # Prepare summary values for the custom layout
    summary_values = {
        'bl_leaders': total_bl,
        'bl_voters': total_bl_voters,
        'bhw_leaders': total_bhw,
        'bhw_voters': total_bhw_voters,
        'tanod_leaders': total_tanod,
        'tanod_voters': total_tanod_voters,
        'total_leaders': total_bl + total_bhw + total_tanod,
        'total_voters': total_bl_voters + total_bhw_voters + total_tanod_voters
    }

    # Create Excel file in memory
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        # Main data sheet (unchanged)
        df = pd.DataFrame(ordered_data)
        df.to_excel(writer, sheet_name='Consolidated Leaders', index=False)
        workbook = writer.book
        main_sheet = writer.sheets['Consolidated Leaders']
        # ... (all previous formatting for main_sheet) ...
        # (keep all previous formatting code for main_sheet)

        # Custom summary sheet
        summary_sheet = workbook.add_worksheet('Overall Summary')
        # Set column widths
        summary_sheet.set_column('A:C', 30)
        # Formats
        title_format = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'font_size': 14})
        header_format = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'border': 1})
        cell_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1})
        bold_center = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter'})

        # Title row
        summary_sheet.merge_range('A1:C1', 'OVERALL SUMMARY', title_format)
        # Header row
        summary_sheet.write('A2', 'Barangay Leaders:', header_format)
        summary_sheet.write('B2', 'Barangay Health Workers:', header_format)
        summary_sheet.write('C2', 'Barangay Tanod:', header_format)
        # Leaders row
        summary_sheet.write('A3', f"{summary_values['bl_leaders']} Leaders", cell_format)
        summary_sheet.write('B3', f"{summary_values['bhw_leaders']} Leaders", cell_format)
        summary_sheet.write('C3', f"{summary_values['tanod_leaders']} Leaders", cell_format)
        # Voters row
        summary_sheet.write('A4', f"{summary_values['bl_voters']} Voters", cell_format)
        summary_sheet.write('B4', f"{summary_values['bhw_voters']} Voters", cell_format)
        summary_sheet.write('C4', f"{summary_values['tanod_voters']} Voters", cell_format)
        # Total row (merged)
        summary_sheet.merge_range('A5:C5', f"Total Leaders: {summary_values['total_leaders']} | Total Voters: {summary_values['total_voters']}", bold_center)

    # ... existing code for output, timestamp, send_file ...

@reports_bp.route('/reports/special_barangay_report/<barangay>')
@login_required
def special_barangay_report(barangay):
    # Query to get summary statistics with distinct leader counts
    stats_query = """
    SELECT 
        COUNT(*) as TRV,
        COUNT(DISTINCT CASE 
            WHEN BL_NAME IS NOT NULL AND BL_NAME != '' 
            THEN BL_NAME 
        END) as BL_COUNT,
        COUNT(DISTINCT CASE 
            WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' 
            THEN BHW_NAME 
        END) as BHW_COUNT,
        COUNT(DISTINCT CASE 
            WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' 
            THEN TANOD_NAME 
        END) as TANOD_COUNT
    FROM voters_record
    WHERE BARANGAY = %s
    """
    stats_result = execute_query(stats_query, (barangay,))
    stats = stats_result[0] if stats_result else {}

    # Query to get voters with their assigned leaders - only showing those with leaders
    query = """
    SELECT 
        NO,
        VOTERS_NAME,
        CASE 
            WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN BL_NAME
            WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN BHW_NAME
            WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN TANOD_NAME
            ELSE NULL
        END as LEADER_NAME,
        CASE 
            WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN 'BL_NAME'
            WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN 'BHW_NAME'
            WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN 'TANOD_NAME'
            ELSE NULL
        END as LEADER_CATEGORY
    FROM voters_record
    WHERE BARANGAY = %s
    AND (
        (BL_NAME IS NOT NULL AND BL_NAME != '') OR 
        (BHW_NAME IS NOT NULL AND BHW_NAME != '') OR 
        (TANOD_NAME IS NOT NULL AND TANOD_NAME != '')
    )
    ORDER BY VOTERS_NAME
    """
    results = execute_query(query, (barangay,))
    
    # Format the data
    numbered_results = []
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'VOTERS_NAME': result['VOTERS_NAME'],
            'LEADER_NAME': result['LEADER_NAME'],
            'LEADER_CATEGORY': result['LEADER_CATEGORY'],
            'REMARKS': ''
        })

    return render_template(
        'reports/special_barangay_report.html',
        barangay=barangay,
        voters=numbered_results,
        total_voters=len(results),
        stats=stats
    )

@reports_bp.route('/reports/overall_list')
@login_required
def overall_list():
    # Query to get all the required data for each barangay
    query = """
    SELECT 
        BARANGAY,
        COUNT(DISTINCT CASE WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN BL_NAME END) as bl_leaders,
        COUNT(DISTINCT CASE WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN BHW_NAME END) as bhw_leaders,
        COUNT(DISTINCT CASE WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN TANOD_NAME END) as tanod_leaders,
        COUNT(CASE WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN 1 END) as total_listed_bl,
        COUNT(CASE WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN 1 END) as total_listed_bhw,
        COUNT(CASE WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN 1 END) as total_listed_tanod
    FROM voters_record
    GROUP BY BARANGAY
    ORDER BY BARANGAY
    """
    results = execute_query(query)
    
    # Organize data for all barangays
    barangay_data = {}
    for row in results:
        barangay_data[row['BARANGAY']] = row
    
    # Ensure all 47 barangays are present
    from datetime import datetime
    BARANGAYS = [
        'POB I', 'POB II', 'POB III', 'POB IV', 'POB V', 'POB VI', 'POB VII', 
        'POB VIII', 'POB IX', 'POB X', 'POB XI', 'ADLAWAN', 'BAGO', 'BALIJUAGAN',
        'BANICA', 'BARRA', 'BATO', 'BAYBAY', 'BOLO', 'CABUGAO', 'CAGAY', 'COGON',
        'CULAJAO', 'CULASI', 'DAYAO', 'DINGINAN', 'DUMOLOG', 'GABU-AN',
        'INZO ARNALDO VILLAGE', 'JUMAGUICJIC', 'LANOT', 'LAWA-AN', 'LIBAS',
        'LIONG', 'LOCTUGAN', 'LONOY', 'MILIBILI', 'MONGPONG', 'OLOTAYAN',
        'PUNTA COGON', 'PUNTA TABUC', 'SAN JOSE', 'SIBAGUAN', 'TALON', 'TANQUE',
        'TANZA', 'TIZA'
    ]
    ordered_data = []
    for idx, barangay in enumerate(BARANGAYS, 1):
        data = barangay_data.get(barangay, {
            'bl_leaders': 0,
            'bhw_leaders': 0,
            'tanod_leaders': 0,
            'total_listed_bl': 0,
            'total_listed_bhw': 0,
            'total_listed_tanod': 0
        })
        # Compute totals
        total_leaders = sum([
            data.get('bl_leaders', 0) or 0,
            data.get('bhw_leaders', 0) or 0,
            data.get('tanod_leaders', 0) or 0
        ])
        total_listed = sum([
            data.get('total_listed_bl', 0) or 0,
            data.get('total_listed_bhw', 0) or 0,
            data.get('total_listed_tanod', 0) or 0
        ])
        # If all values are zero, set all to blank
        if total_leaders == 0 and total_listed == 0:
            ordered_data.append({
                'no': idx,
                'barangay': barangay,
                'bl_leaders': '',
                'bhw_leaders': '',
                'tanod_leaders': '',
                'total_leaders': '',
                'total_listed_bl': '',
                'total_listed_bhw': '',
                'total_listed_tanod': '',
                'total_listed': '',
                'remarks': ''
            })
        else:
            ordered_data.append({
                'no': idx,
                'barangay': barangay,
                'bl_leaders': data.get('bl_leaders', 0) or '',
                'bhw_leaders': data.get('bhw_leaders', 0) or '',
                'tanod_leaders': data.get('tanod_leaders', 0) or '',
                'total_leaders': total_leaders,
                'total_listed_bl': data.get('total_listed_bl', 0) or '',
                'total_listed_bhw': data.get('total_listed_bhw', 0) or '',
                'total_listed_tanod': data.get('total_listed_tanod', 0) or '',
                'total_listed': total_listed,
                'remarks': ''
            })
    # Compute overall totals
    overall_totals = {
        'bl_leaders': 0,
        'bhw_leaders': 0,
        'tanod_leaders': 0,
        'total_leaders': 0,
        'total_listed_bl': 0,
        'total_listed_bhw': 0,
        'total_listed_tanod': 0,
        'total_listed': 0
    }
    for row in ordered_data:
        # Only sum if not blank
        for key in overall_totals:
            value = row.get(key)
            if isinstance(value, int):
                overall_totals[key] += value
    return render_template('reports/overall_list.html', barangay_data=ordered_data, current_date=datetime.now().strftime('%B %d, %Y'), overall_totals=overall_totals)

@reports_bp.route('/reports/export_special_barangay_report/<barangay>')
@login_required
def export_special_barangay_report(barangay):
    import pandas as pd
    import io
    from datetime import datetime
    from flask import send_file

    # Query to get summary statistics with distinct leader counts
    stats_query = """
    SELECT 
        COUNT(*) as TRV,
        COUNT(DISTINCT CASE 
            WHEN BL_NAME IS NOT NULL AND BL_NAME != '' 
            THEN BL_NAME 
        END) as BL_COUNT,
        COUNT(DISTINCT CASE 
            WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' 
            THEN BHW_NAME 
        END) as BHW_COUNT,
        COUNT(DISTINCT CASE 
            WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' 
            THEN TANOD_NAME 
        END) as TANOD_COUNT
    FROM voters_record
    WHERE BARANGAY = %s
    """
    stats_result = execute_query(stats_query, (barangay,))
    stats = stats_result[0] if stats_result else {}

    # Query to get voters with their assigned leaders - only showing those with leaders
    query = """
    SELECT 
        NO,
        VOTERS_NAME,
        CASE 
            WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN BL_NAME
            WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN BHW_NAME
            WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN TANOD_NAME
            ELSE NULL
        END as LEADER_NAME,
        CASE 
            WHEN BL_NAME IS NOT NULL AND BL_NAME != '' THEN 'BL_NAME'
            WHEN BHW_NAME IS NOT NULL AND BHW_NAME != '' THEN 'BHW_NAME'
            WHEN TANOD_NAME IS NOT NULL AND TANOD_NAME != '' THEN 'TANOD_NAME'
            ELSE NULL
        END as LEADER_CATEGORY
    FROM voters_record
    WHERE BARANGAY = %s
    AND (
        (BL_NAME IS NOT NULL AND BL_NAME != '') OR 
        (BHW_NAME IS NOT NULL AND BHW_NAME != '') OR 
        (TANOD_NAME IS NOT NULL AND TANOD_NAME != '')
    )
    ORDER BY NO
    """
    results = execute_query(query, (barangay,))

    # Format the data for the table
    table_data = []
    for i, result in enumerate(results, 1):
        table_data.append({
            'NO.': i,
            "VOTERS NAME": result['VOTERS_NAME'],
            "NAME OF THE LEADER": result['LEADER_NAME'],
            "CATEGORY": (result['LEADER_CATEGORY'] or '').replace('_NAME', ''),
            "REMARKS": ''
        })

    # Prepare summary stats for the mini table
    summary_data = [
        ["TRV", stats.get('TRV', 0)],
        ["Total BL", stats.get('BL_COUNT', 0)],
        ["Total BHW", stats.get('BHW_COUNT', 0)],
        ["Total TANOD", stats.get('TANOD_COUNT', 0)],
        ["Total Listed", len(table_data)]
    ]

    # Create Excel file in memory
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        # Write everything in one worksheet
        sheet_name = 'Voter List'
        df = pd.DataFrame(table_data)
        df.to_excel(writer, sheet_name=sheet_name, index=False, startrow=len(summary_data) + 3)
        workbook = writer.book
        ws = writer.sheets[sheet_name]
        # Write the title
        ws.write(0, 0, f"{barangay} - Voter List with Leaders")
        # Write the summary table above the main table
        for idx, (label, value) in enumerate(summary_data, 1):
            ws.write(idx, 0, label)
            ws.write(idx, 1, value)
        # Format columns
        ws.set_column('A:A', 6)
        ws.set_column('B:B', 30)
        ws.set_column('C:C', 30)
        ws.set_column('D:D', 12)
        ws.set_column('E:E', 12)
    output.seek(0)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    download_name = f'special_barangay_report_{barangay}_{timestamp}.xlsx'
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=download_name
    )

@reports_bp.route('/reports/export_bhw_leaders/<barangay>')
@login_required
def export_bhw_leaders(barangay):
    # Get the date parameter from request
    selected_date = request.args.get('date')

    # Base query
    base_query = """
    SELECT 
        BHW_NAME as LEADER,
        COUNT(*) as NO_OF_VOTERS
    FROM voters_record 
    WHERE BHW_NAME IS NOT NULL 
    AND BHW_NAME != ''
    AND BARANGAY = %s
    """
    
    params = [barangay]
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            base_query += """ AND (
                updated_at IS NULL 
                OR updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add grouping and ordering
    base_query += " GROUP BY BHW_NAME ORDER BY BHW_NAME"
    
    # Execute the query
    results = execute_query(base_query, tuple(params))
    
    # Format the data
    formatted_data = []
    for i, result in enumerate(results, 1):
        formatted_data.append({
            'NO.': i,
            'LEADER': result['LEADER'],
            'NO. OF VOTERS': result['NO_OF_VOTERS']
        })
    
    # Format the selected date for title if provided
    date_title = ""
    if selected_date:
        try:
            formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
            date_title = f" (As of {formatted_date})"
        except ValueError:
            pass
    
    # Convert to DataFrame
    df = pd.DataFrame(formatted_data)
    
    # Create Excel file in memory
    output = io.BytesIO()
    
    # Create ExcelWriter object
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        # Write DataFrame to Excel
        df.to_excel(writer, sheet_name='BHW List', index=False)
        
        # Get workbook and worksheet objects
        workbook = writer.book
        worksheet = writer.sheets['BHW List']
        
        # Add formats
        header_format = workbook.add_format({
            'bold': True,
            'border': 1,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#f0f0f0'
        })
        
        cell_format = workbook.add_format({
            'border': 1,
            'align': 'center',
            'valign': 'vcenter'
        })
        
        # Set column widths
        worksheet.set_column('A:A', 8)   # NO.
        worksheet.set_column('B:B', 40)  # LEADER
        worksheet.set_column('C:C', 15)  # NO. OF VOTERS
        
        # Format headers
        for col_num, value in enumerate(df.columns.values):
            worksheet.write(0, col_num, value, header_format)
        
        # Format cells
        for row_num in range(len(df)):
            for col_num in range(len(df.columns)):
                worksheet.write(row_num + 1, col_num, df.iloc[row_num, col_num], cell_format)
        
        # Add title
        title_format = workbook.add_format({
            'bold': True,
            'font_size': 14,
            'align': 'center',
            'valign': 'vcenter'
        })
        worksheet.merge_range('A1:C1', f'BARANGAY {barangay} - BHW LIST{date_title}', title_format)
        
        # Move the data down one row to accommodate the title
        worksheet.write_row('A2', df.columns, header_format)
        for row_num in range(len(df)):
            worksheet.write_row(row_num + 2, 0, df.iloc[row_num], cell_format)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    download_name = f'bhw_list_{barangay}_{timestamp}.xlsx'
    
    # Prepare the response
    output.seek(0)
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=download_name
    )

@reports_bp.route('/reports/export_tanod_leaders/<barangay>')
@login_required
def export_tanod_leaders(barangay):
    # Get the date parameter from request
    selected_date = request.args.get('date')

    # Base query
    base_query = """
    SELECT 
        TANOD_NAME as LEADER,
        COUNT(*) as NO_OF_VOTERS
    FROM voters_record 
    WHERE TANOD_NAME IS NOT NULL 
    AND TANOD_NAME != ''
    AND BARANGAY = %s
    """
    
    params = [barangay]
    
    # Add date filter if specified
    if selected_date:
        # Convert to datetime object to validate
        try:
            selected_datetime = datetime.strptime(selected_date, '%Y-%m-%d')
            # Add one day to include all records from the selected date
            next_day = (selected_datetime + timedelta(days=1)).strftime('%Y-%m-%d')
            
            base_query += """ AND (
                updated_at IS NULL 
                OR updated_at < %s
            )"""
            params.append(next_day)
        except ValueError:
            # Invalid date format, ignore date filter
            pass
    
    # Add grouping and ordering
    base_query += " GROUP BY TANOD_NAME ORDER BY TANOD_NAME"
    
    # Execute the query
    results = execute_query(base_query, tuple(params))
    
    # Format the data
    formatted_data = []
    for i, result in enumerate(results, 1):
        formatted_data.append({
            'NO.': i,
            'LEADER': result['LEADER'],
            'NO. OF VOTERS': result['NO_OF_VOTERS']
        })
    
    # Format the selected date for title if provided
    date_title = ""
    if selected_date:
        try:
            formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
            date_title = f" (As of {formatted_date})"
        except ValueError:
            pass
    
    # Convert to DataFrame
    df = pd.DataFrame(formatted_data)
    
    # Create Excel file in memory
    output = io.BytesIO()
    
    # Create ExcelWriter object
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        # Write DataFrame to Excel
        df.to_excel(writer, sheet_name='Tanod List', index=False)
        
        # Get workbook and worksheet objects
        workbook = writer.book
        worksheet = writer.sheets['Tanod List']
        
        # Add formats
        header_format = workbook.add_format({
            'bold': True,
            'border': 1,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#f0f0f0'
        })
        
        cell_format = workbook.add_format({
            'border': 1,
            'align': 'center',
            'valign': 'vcenter'
        })
        
        # Set column widths
        worksheet.set_column('A:A', 8)   # NO.
        worksheet.set_column('B:B', 40)  # LEADER
        worksheet.set_column('C:C', 15)  # NO. OF VOTERS
        
        # Format headers
        for col_num, value in enumerate(df.columns.values):
            worksheet.write(0, col_num, value, header_format)
        
        # Format cells
        for row_num in range(len(df)):
            for col_num in range(len(df.columns)):
                worksheet.write(row_num + 1, col_num, df.iloc[row_num, col_num], cell_format)
        
        # Add title
        title_format = workbook.add_format({
            'bold': True,
            'font_size': 14,
            'align': 'center',
            'valign': 'vcenter'
        })
        worksheet.merge_range('A1:C1', f'BARANGAY {barangay} - TANOD LIST{date_title}', title_format)
        
        # Move the data down one row to accommodate the title
        worksheet.write_row('A2', df.columns, header_format)
        for row_num in range(len(df)):
            worksheet.write_row(row_num + 2, 0, df.iloc[row_num], cell_format)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    download_name = f'tanod_list_{barangay}_{timestamp}.xlsx'
    
    # Prepare the response
    output.seek(0)
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=download_name
    )

@reports_bp.route('/reports/rice_beneficiary_list')
@login_required
def rice_beneficiary_list():
    query = """
    SELECT 
        BARANGAY,
        COUNT(CASE WHEN RICE_BENEFICIARY_1 = '1' THEN 1 END) as total_beneficiaries
    FROM voters_record
    GROUP BY BARANGAY
    """
    results = execute_query(query)
    # Map results for easy lookup
    rice_data = {row['BARANGAY']: row['total_beneficiaries'] for row in results}
    # Prepare ordered data for all 47 barangays
    ordered_data = []
    total_beneficiaries = 0
    for barangay in BARANGAYS:
        count = rice_data.get(barangay, 0)
        ordered_data.append({
            'barangay': barangay,
            'total_beneficiaries': count
        })
        total_beneficiaries += count
    return render_template(
        'reports/rice_beneficiary_list.html',
        barangay_data=ordered_data,
        total_beneficiaries=total_beneficiaries
    )

@reports_bp.route('/reports/rice_beneficiary_list/<barangay>')
@login_required
def rice_beneficiary_list_barangay(barangay):
    query = """
    SELECT 
        NO,
        VOTERS_NAME,
        PRECINCT_NO,
        SITIO,
        RB_FAMILY_RELATION,
        RICE_BENEFICIARY_1,
        RICE_BENEFICIARY_HEAD_2,
        RBH_NAME
    FROM voters_record
    WHERE BARANGAY = %s
    ORDER BY VOTERS_NAME
    """
    results = execute_query(query, (barangay,))
    numbered_results = []
    for i, result in enumerate(results, 1):
        numbered_results.append({
            'NO': i,
            'VOTERS_NAME': result['VOTERS_NAME'],
            'PRECINCT_NO': result['PRECINCT_NO'],
            'SITIO': result['SITIO'],
            'RB_FAMILY_RELATION': result.get('RB_FAMILY_RELATION', ''),
            'RICE_BENEFICIARY_1': result.get('RICE_BENEFICIARY_1', ''),
            'RICE_BENEFICIARY_HEAD_2': result.get('RICE_BENEFICIARY_HEAD_2', ''),
            'RBH_NAME': result.get('RBH_NAME', '')
        })
    return render_template(
        'reports/rice_beneficiary_list_detail.html',
        barangay=barangay,
        voters=numbered_results,
        total_voters=len(results)
    )

@reports_bp.route('/reports/export_rice_beneficiary_list/<barangay>')
@login_required
def export_rice_beneficiary_list(barangay):
    import pandas as pd
    import io
    from datetime import datetime
    from flask import send_file

    query = """
    SELECT 
        VOTERS_NAME,
        PRECINCT_NO,
        SITIO,
        RB_FAMILY_RELATION,
        RICE_BENEFICIARY_1,
        RICE_BENEFICIARY_HEAD_2,
        RBH_NAME
    FROM voters_record
    WHERE BARANGAY = %s
    ORDER BY VOTERS_NAME
    """
    results = execute_query(query, (barangay,))
    data = []
    for i, row in enumerate(results, 1):
        data.append({
            'NO.': i,
            "VOTER'S NAME": row['VOTERS_NAME'],
            'PRECINCT NO.': row['PRECINCT_NO'],
            'BARANGAY': barangay,
            'SITIO': row['SITIO'],
            'RB FAMILY RELATION': row.get('RB_FAMILY_RELATION', ''),
            'RICE BENEFICIARY': '✓' if row.get('RICE_BENEFICIARY_1', '') == '1' else '',
            'RICE BENEFICIARY HEAD': '✓' if row.get('RICE_BENEFICIARY_HEAD_2', '') == '1' else '',
            'RBH NAME': row.get('RBH_NAME', '')
        })
    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Rice Beneficiary List')
    output.seek(0)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    download_name = f'rice_beneficiary_list_{barangay}_{timestamp}.xlsx'
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=download_name
    )