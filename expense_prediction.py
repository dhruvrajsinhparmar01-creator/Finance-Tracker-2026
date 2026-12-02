import numpy as np
from sklearn.linear_model import LinearRegression


def predict_next_month_expense(monthly_expenses):

    if len(monthly_expenses) < 3:
        return None

    X = np.array(range(1, len(monthly_expenses) + 1)).reshape(-1, 1)

    Y = np.array(monthly_expenses)

    model = LinearRegression()

    model.fit(X, Y)

    next_month = np.array([[len(monthly_expenses) + 1]])

    prediction = model.predict(next_month)

    return max(0, round(prediction[0], 2))