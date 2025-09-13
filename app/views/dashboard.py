from flask import Blueprint, render_template, request, make_response
from flask_login import current_user, login_required
from app.models import Transaction
from datetime import datetime
import pandas as pd
import plotly.express as px
from plotly.offline import plot
import calendar
from app import db
# from sqlalchemy import extract
# export
from io import StringIO, BytesIO
from openpyxl import Workbook
import csv

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
@login_required
def index():
    # Get current month and year
    now = datetime.now()
    month = now.month
    year = now.year

    # Get transactions for current month
    transactions = Transaction.query.filter(
        Transaction.user_id == current_user.id,
        db.extract('year', Transaction.date) == year,
        db.extract('month', Transaction.date) == month
    ).all()

    # Calculate totals
    income = sum(t.amount for t in transactions if t.type == 'income')
    expenses = sum(t.amount for t in transactions if t.type == 'expense')
    balance = income - expenses

    # Prepare data for charts
    df = pd.DataFrame([(t.amount, t.category, t.type) for t in transactions],
                     columns=['amount', 'category', 'type'])

    # Expense by category chart
    if not df.empty:
        expense_df = df[df['type'] == 'expense']
        if not expense_df.empty:
            expense_fig = px.pie(expense_df, values='amount', names='category',
                                title='Expenses by Category')
            expense_plot = plot(expense_fig, output_type='div')
        else:
            expense_plot = None

        # Monthly trend chart
        all_transactions = Transaction.query.filter_by(user_id=current_user.id).all()
        trend_df = pd.DataFrame([(t.amount, t.date.strftime('%Y-%m'), t.type)
                               for t in all_transactions],
                              columns=['amount', 'month', 'type'])

        if not trend_df.empty:
            trend_df = trend_df.groupby(['month', 'type']).sum().reset_index()
            trend_fig = px.line(trend_df, x='month', y='amount', color='type',
                               title='Monthly Income vs Expenses')
            trend_plot = plot(trend_fig, output_type='div')
        else:
            trend_plot = None
    else:
        expense_plot = None
        trend_plot = None

    return render_template('dashboard.html',
                         income=income,
                         expenses=expenses,
                         balance=balance,
                         expense_plot=expense_plot,
                         trend_plot=trend_plot,
                         month_name=calendar.month_name[month],
                         year=year)

@dashboard_bp.route('/reports')
@login_required
def reports():
    # Get filter parameters from request
    year = request.args.get('year', datetime.now().year, type=int)
    month = request.args.get('month', None, type=int)

    # Base query
    query = Transaction.query.filter_by(user_id=current_user.id)

    # Apply filters
    if year:
        query = query.filter(db.extract('year', Transaction.date) == year)
    if month:
        query = query.filter(db.extract('month', Transaction.date) == month)

    # Get filtered transactions
    transactions = query.order_by(Transaction.date.desc()).all()

    # Calculate totals
    total_income = sum(t.amount for t in transactions if t.type == 'income')
    total_expenses = sum(t.amount for t in transactions if t.type == 'expense')

    # Get available years for filter dropdown
    years = db.session.query(db.extract('year', Transaction.date)).filter_by(user_id=current_user.id).distinct().all()
    years = [y[0] for y in years] if years else [datetime.now().year]

    # Prepare data for charts (using Plotly)
    df = pd.DataFrame([(t.amount, t.category, t.type, t.date.strftime('%Y-%m'))
                    for t in transactions],
                    columns=['amount', 'category', 'type', 'month'])

    # Expense by category chart
    if not df.empty:
        expense_df = df[df['type'] == 'expense']
        if not expense_df.empty:
            expense_fig = px.pie(expense_df, values='amount', names='category',
                               title='Expenses by Category')
            expense_plot = plot(expense_fig, output_type='div')
        else:
            expense_plot = None

        # Monthly breakdown chart
        monthly_df = df.groupby(['month', 'type']).sum().reset_index()
        monthly_fig = px.bar(monthly_df, x='month', y='amount', color='type',
                           barmode='group', title='Monthly Breakdown')
        monthly_plot = plot(monthly_fig, output_type='div')
    else:
        expense_plot = None
        monthly_plot = None

    return render_template('reports.html',
                         transactions=transactions,
                         total_income=total_income,
                         total_expenses=total_expenses,
                         expense_plot=expense_plot,
                         monthly_plot=monthly_plot,
                         selected_year=year,
                         selected_month=month,
                         years=years,
                         months=list(enumerate(calendar.month_name[1:], 1)))


@dashboard_bp.route('/export/reports')
@login_required
def export_reports():
    # Get filter parameters (sama seperti route reports)
    year = request.args.get('year', datetime.now().year, type=int)
    month = request.args.get('month', None, type=int)
    export_type = request.args.get('type', 'csv')  # csv atau excel

    # Build query (sama seperti route reports)
    query = Transaction.query.filter_by(user_id=current_user.id)
    if year:
        query = query.filter(db.extract('year', Transaction.date) == year)
    if month:
        query = query.filter(db.extract('month', Transaction.date) == month)

    transactions = query.order_by(Transaction.date.desc()).all()

    if export_type == 'csv':
        # Export CSV
        si = StringIO()
        cw = csv.writer(si)

        # Header
        cw.writerow(['Date', 'Type', 'Category', 'Description', 'Amount'])

        # Data
        for t in transactions:
            cw.writerow([
                t.date.strftime('%Y-%m-%d'),
                t.type.capitalize(),
                t.category,
                t.description or '',
                f"{t.amount:.2f}"
            ])

        output = make_response(si.getvalue())
        output.headers["Content-Disposition"] = f"attachment; filename=transactions_{year}_{month or 'all'}.csv"
        output.headers["Content-type"] = "text/csv"
        return output

    else:  # Excel
        # Create workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Transactions"

        # Header
        ws.append(['Date', 'Type', 'Category', 'Description', 'Amount'])

        # Data
        for t in transactions:
            ws.append([
                t.date.strftime('%Y-%m-%d'),
                t.type.capitalize(),
                t.category,
                t.description or '',
                float(t.amount)
            ])

        # Format columns
        for column in ['A', 'B', 'C', 'D']:
            ws.column_dimensions[column].width = 20
        ws.column_dimensions['E'].width = 15

        # Save to BytesIO
        virtual_workbook = BytesIO()
        wb.save(virtual_workbook)
        virtual_workbook.seek(0)

        output = make_response(virtual_workbook.read())
        output.headers["Content-Disposition"] = f"attachment; filename=transactions_{year}_{month or 'all'}.xlsx"
        output.headers["Content-type"] = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return output



# @dashboard_bp.route('/export/reports')
# def export_reports():
#     data = Transaction.query.filter_by(user_id=current_user.id).all()

#     # Convert to DataFrame
#     df = pd.DataFrame([{
#         'Tanggal': t.date.strftime('%Y-%m-%d'),
#         'Tipe': t.type,
#         'Kategori': t.category,
#         'Deskripsi': t.description,
#         'Jumlah': t.amount
#     } for t in data])

#     # Export ke Excel
#     excel_file = BytesIO()
#     df.to_excel(excel_file, index=False, engine='openpyxl')  # atau gunakan xlsxwriter
#     excel_file.seek(0)

#     output = make_response(excel_file.read())
#     output.headers["Content-Disposition"] = "attachment; filename=laporan.xlsx"
#     output.headers["Content-type"] = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
#     return output
