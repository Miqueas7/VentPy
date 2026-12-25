/**
 * @file trend.hpp
 * @brief Recta de tendencia por mínimos cuadrados con intervalo de predicción.
 *
 * Sirve para proyectar una magnitud medida cada cierto tiempo (la cobertura o las
 * fugas de los aforos periódicos) y ver cuándo cruza un umbral. Es criterio de
 * ingeniería: ninguna norma de las cuatro exige esta proyección.
 *
 * Con n pares (x, y):
 *   b = Sxy / Sxx,  a = ȳ − b·x̄,  s = √(SSE / (n − 2)),  R² = 1 − SSE / Syy
 * y el intervalo de predicción de una observación nueva en x0:
 *   ŷ0 ± t(1 − α/2, n − 2) · s · √(1 + 1/n + (x0 − x̄)² / Sxx)
 * (Montgomery & Runger, Applied Statistics and Probability for Engineers, §11-6).
 * El cuantil t sale de la beta incompleta regularizada (Press et al., Numerical
 * Recipes, §6.4), sin dependencias.
 *
 * @copyright 2026 VentPy Project
 */

#pragma once

#include <cmath>
#include <cstddef>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/validation.hpp"

namespace ventpy {

namespace detail {

// Fracción continua de la beta incompleta (Lentz modificado, Numerical Recipes betacf).
inline double beta_continued_fraction(double a, double b, double x) {
    constexpr double tiny = 1e-300, eps = 1e-15;
    const double qab = a + b, qap = a + 1.0, qam = a - 1.0;
    double c = 1.0, d = 1.0 - qab * x / qap;
    if (std::fabs(d) < tiny) d = tiny;
    d = 1.0 / d;
    double h = d;
    for (int m = 1; m <= 300; ++m) {
        const double m2 = 2.0 * m;
        double aa = m * (b - m) * x / ((qam + m2) * (a + m2));
        d = 1.0 + aa * d;
        if (std::fabs(d) < tiny) d = tiny;
        c = 1.0 + aa / c;
        if (std::fabs(c) < tiny) c = tiny;
        d = 1.0 / d;
        h *= d * c;
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
        d = 1.0 + aa * d;
        if (std::fabs(d) < tiny) d = tiny;
        c = 1.0 + aa / c;
        if (std::fabs(c) < tiny) c = tiny;
        d = 1.0 / d;
        const double del = d * c;
        h *= del;
        if (std::fabs(del - 1.0) < eps) break;
    }
    return h;
}

// Beta incompleta regularizada I_x(a, b).
inline double incomplete_beta(double a, double b, double x) {
    if (x <= 0.0) return 0.0;
    if (x >= 1.0) return 1.0;
    const double front = std::exp(std::lgamma(a + b) - std::lgamma(a) - std::lgamma(b) +
                                  a * std::log(x) + b * std::log(1.0 - x));
    if (x < (a + 1.0) / (a + b + 2.0)) return front * beta_continued_fraction(a, b, x) / a;
    return 1.0 - front * beta_continued_fraction(b, a, 1.0 - x) / b;
}

// Función de distribución de la t de Student para t >= 0.
inline double student_t_cdf(double t, double dof) {
    return 1.0 - 0.5 * incomplete_beta(dof / 2.0, 0.5, dof / (dof + t * t));
}

}  // namespace detail

/// Cuantil de la t de Student: el t con P(T <= t) = p, para 0.5 <= p < 1.
inline double student_t_quantile(double p, double dof) {
    validation::require_finite(p, "p");
    validation::require_finite(dof, "dof");
    if (!(p >= 0.5 && p < 1.0) || !(dof > 0.0)) {
        throw std::invalid_argument(
            "Domain error [VentPy]: student_t_quantile needs 0.5 <= p < 1 and dof > 0.");
    }
    double lo = 0.0, hi = 1.0;
    while (detail::student_t_cdf(hi, dof) < p) hi *= 2.0;
    for (int i = 0; i < 200 && hi - lo > 1e-13 * hi; ++i) {
        const double mid = 0.5 * (lo + hi);
        (detail::student_t_cdf(mid, dof) < p ? lo : hi) = mid;
    }
    return 0.5 * (lo + hi);
}

/// Ajuste en un punto x: la recta y su intervalo de predicción.
struct TrendPrediction {
    double x = 0.0;
    double fit = 0.0;    ///< valor de la recta
    double low = 0.0;    ///< límite inferior del intervalo de predicción
    double high = 0.0;   ///< límite superior
};

/// Recta ajustada por mínimos cuadrados (auditable).
struct LinearTrend {
    std::size_t n = 0;
    double slope = 0.0;
    double intercept = 0.0;
    double r_squared = 0.0;
    double residual_std = 0.0;   ///< s = √(SSE / (n − 2))
    double confidence = 0.95;
    double t_critical = 0.0;     ///< t(1 − α/2, n − 2)
    double x_mean = 0.0;
    double sxx = 0.0;

    /// Recta e intervalo de predicción de una observación nueva en x.
    [[nodiscard]] TrendPrediction predict(double x) const {
        validation::require_finite(x, "x");
        const double fit = intercept + slope * x;
        const double half = t_critical * residual_std *
                            std::sqrt(1.0 + 1.0 / static_cast<double>(n) +
                                      (x - x_mean) * (x - x_mean) / sxx);
        return {x, fit, fit - half, fit + half};
    }

    /// x donde la recta vale level; vacío si la recta es horizontal.
    [[nodiscard]] std::optional<double> crossing(double level) const {
        validation::require_finite(level, "level");
        if (slope == 0.0) return std::nullopt;
        return (level - intercept) / slope;
    }
};

class TrendCalculator {
public:
    /**
     * @brief Ajusta y = a + b·x por mínimos cuadrados.
     * @param confidence nivel del intervalo de predicción, en [0.5, 1).
     * @throws std::invalid_argument con menos de 3 puntos, tamaños distintos,
     *         valores no finitos o todas las x iguales.
     */
    [[nodiscard]] static LinearTrend fit(const std::vector<double>& x,
                                         const std::vector<double>& y,
                                         double confidence = 0.95) {
        validation::require_finite(confidence, "confidence");
        if (!(confidence >= 0.5 && confidence < 1.0)) {
            throw std::invalid_argument(
                "Domain error [VentPy]: confidence must be 0.5 or more and below 1 (e.g. 0.95).");
        }
        if (x.size() != y.size()) {
            throw std::invalid_argument("Domain error [VentPy]: x and y must have the same length.");
        }
        if (x.size() < 3) {
            throw std::invalid_argument(
                "Domain error [VentPy]: a trend needs 3 points or more (2 leave no residual).");
        }
        const auto n = static_cast<double>(x.size());
        double xm = 0.0, ym = 0.0;
        for (std::size_t i = 0; i < x.size(); ++i) {
            validation::require_finite(x[i], "x");
            validation::require_finite(y[i], "y");
            xm += x[i];
            ym += y[i];
        }
        xm /= n;
        ym /= n;
        double sxx = 0.0, sxy = 0.0, syy = 0.0;
        for (std::size_t i = 0; i < x.size(); ++i) {
            sxx += (x[i] - xm) * (x[i] - xm);
            sxy += (x[i] - xm) * (y[i] - ym);
            syy += (y[i] - ym) * (y[i] - ym);
        }
        if (!(sxx > 0.0)) {
            throw std::invalid_argument(
                "Domain error [VentPy]: every x is the same; a trend needs two different x.");
        }
        LinearTrend t;
        t.n = x.size();
        t.slope = sxy / sxx;
        t.intercept = ym - t.slope * xm;
        double sse = 0.0;
        for (std::size_t i = 0; i < x.size(); ++i) {
            const double r = y[i] - (t.intercept + t.slope * x[i]);
            sse += r * r;
        }
        t.r_squared = syy > 0.0 ? 1.0 - sse / syy : 1.0;   // y constante: ajuste perfecto
        t.residual_std = std::sqrt(sse / (n - 2.0));
        t.confidence = confidence;
        t.t_critical = student_t_quantile(0.5 + confidence / 2.0, n - 2.0);
        t.x_mean = xm;
        t.sxx = sxx;
        return t;
    }
};

}  // namespace ventpy
