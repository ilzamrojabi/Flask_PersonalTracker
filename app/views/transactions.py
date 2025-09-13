from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import current_user, login_required
from app import db
from app.models import Transaction
from datetime import datetime

transactions_bp = Blueprint('transactions', __name__)

@transactions_bp.route('/transactions')
@login_required
def list_transactions():
    page = request.args.get('page', 1, type=int)
    transactions = Transaction.query.filter_by(user_id=current_user.id)\
        .order_by(Transaction.date.desc())\
        .paginate(page=page, per_page=10)
    return render_template('transactions/list.html', transactions=transactions)

@transactions_bp.route('/transaction/add', methods=['GET', 'POST'])
@login_required
def add_transaction():
    if request.method == 'POST':
        amount = float(request.form['amount'])
        category = request.form['category']
        description = request.form['description']
        type = request.form['type']

        transaction = Transaction(
            amount=amount,
            category=category,
            description=description,
            type=type,
            user_id=current_user.id
        )
        db.session.add(transaction)
        db.session.commit()
        #flash('Transaction added successfully!', 'success')
        flash("Transaction added successfully!", "transaction")
        return redirect(url_for('transactions.list_transactions'))
    return render_template('transactions/add.html')

@transactions_bp.route('/transaction/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_transaction(id):
    transaction = Transaction.query.get_or_404(id)
    if transaction.owner != current_user:
        abort(403)

    if request.method == 'POST':
        transaction.amount = float(request.form['amount'])
        transaction.category = request.form['category']
        transaction.description = request.form['description']
        transaction.type = request.form['type']
        db.session.commit()
        flash('Transaction updated successfully!', 'success')
        return redirect(url_for('transactions.list_transactions'))

    return render_template('transactions/edit.html', transaction=transaction)

@transactions_bp.route('/transaction/<int:id>/delete', methods=['POST'])
@login_required
def delete_transaction(id):
    transaction = Transaction.query.get_or_404(id)
    if transaction.owner != current_user:
        abort(403)
    db.session.delete(transaction)
    db.session.commit()
    flash('Transaction deleted successfully!', 'success')
    return redirect(url_for('transactions.list_transactions'))