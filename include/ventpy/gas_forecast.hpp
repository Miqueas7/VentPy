/**
 * @file gas_forecast.hpp
 * @brief Pronóstico de gases a corto plazo con el suavizado exponencial de Holt (P6).
 *
 * Nivel y tendencia (Holt 1957):
 *   l_t = α y_t + (1 − α)(l_{t−1} + b_{t−1});  b_t = β (l_t − l_{t−1}) + (1 − β) b_{t−1}
 *   ŷ_{t+h} = l_t + h b_t
 * α y β se ajustan por rejilla (0.05 a 0.95, paso 0.05) minimizando el error
 * cuadrático de un paso. Intervalo de predicción a h pasos (Hyndman y
 * Athanasopoulos, Forecasting: Principles and Practice, varianzas del
 * suavizado exponencial): σ²[1 + (h−1)(α² + αβh + β²h(2h−1)/6)], con t de
 * Student. Una concentración no es negativa: el pronóstico y la banda no bajan
 * de 0.
 *
 * Es una proyección de la tendencia (criterio de ingeniería), NO un sistema de
 * alarma: las alarmas son las del monitoreo continuo.
 *
 * @copyright 2026 VentPy Project
 */
#pragma once

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/trend.hpp"
#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

class GasForecaster {
public:
    static constexpr size_t kMinReadings = 12;

    /// Factor de varianza de Holt a h pasos: 1 + (h−1)(α² + αβh + β²h(2h−1)/6).
    [[nodiscard]] static double variance_factor(double alpha, double beta, int h) {
        const double hh = static_cast<double>(h);
        return 1.0 + (hh - 1.0) * (alpha * alpha + alpha * beta * hh
                                   + beta * beta * hh * (2.0 * hh - 1.0) / 6.0);
    }

    [[nodiscard]] static GasForecast forecast(
        const std::vector<double>& values, int horizon_steps, double confidence
    ) {
        if (values.size() < kMinReadings) {
            throw std::invalid_argument(
                "[VentPy] gas forecast: needs 12 readings or more in a row (got "
                + std::to_string(values.size()) + ")");
        }
        if (horizon_steps < 1 || static_cast<size_t>(horizon_steps) > values.size()) {
            throw std::invalid_argument(
                "[VentPy] gas forecast: the horizon must be 1 step or more and not longer "
                "than the readings used (" + std::to_string(values.size()) + " steps)");
        }
        validation::require_in_range(confidence, 0.5, 0.999,
            "confidence [-] - Confidence of the prediction band");
        for (double v : values) {
            validation::require_non_negative(v, "value - Gas concentration of a reading");
        }

        GasForecast r;
        double best = std::numeric_limits<double>::infinity();
        for (int i = 1; i <= 19; ++i) {
            for (int j = 1; j <= 19; ++j) {
                const double a = i / 20.0, b = j / 20.0;   // 0.05 a 0.95, sin arrastre
                double sse = 0.0, level = 0.0, trend = 0.0;
                fit(values, a, b, sse, level, trend);
                if (sse < best - 1e-12) {
                    best = sse;
                    r.alpha = a;
                    r.beta = b;
                    r.level = level;
                    r.trend = trend;
                }
            }
        }
        // m = n − 2 errores de un paso; dos parámetros ajustados.
        const double dof = static_cast<double>(values.size()) - 4.0;
        r.sigma = std::sqrt(best / dof);
        r.n_used = values.size();
        const double t = student_t_quantile(0.5 + confidence / 2.0, dof);
        for (int h = 1; h <= horizon_steps; ++h) {
            const double f = r.level + h * r.trend;
            const double half = t * r.sigma * std::sqrt(variance_factor(r.alpha, r.beta, h));
            r.forecast.push_back(std::max(0.0, f));
            r.lower.push_back(std::max(0.0, f - half));
            r.upper.push_back(std::max(0.0, f + half));
        }
        return r;
    }

private:
    static void fit(const std::vector<double>& y, double a, double b,
                    double& sse, double& level, double& trend) {
        level = y[0];
        trend = y[1] - y[0];
        sse = 0.0;
        for (size_t t = 1; t < y.size(); ++t) {
            const double e = y[t] - (level + trend);
            if (t >= 2) sse += e * e;
            const double next = a * y[t] + (1.0 - a) * (level + trend);
            trend = b * (next - level) + (1.0 - b) * trend;
            level = next;
        }
    }
};

} // namespace ventpy
