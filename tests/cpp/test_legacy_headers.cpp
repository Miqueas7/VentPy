/**
 * @file test_legacy_headers.cpp
 * @brief Los nombres anteriores de las cabeceras siguen compilando en la 0.5.
 */
#include <gtest/gtest.h>

#include "ventpy/caudal_equipo.hpp"
#include "ventpy/caudal_explosivos.hpp"
#include "ventpy/caudal_fugas.hpp"
#include "ventpy/caudal_personal.hpp"
#include "ventpy/caudal_polvo.hpp"
#include "ventpy/caudal_termico.hpp"
#include "ventpy/cobertura.hpp"
#include "ventpy/ducto.hpp"
#include "ventpy/limites_gases.hpp"
#include "ventpy/normativa.hpp"
#include "ventpy/red.hpp"
#include "ventpy/ventilador.hpp"

TEST(LegacyHeaders, NombresAnterioresDanLasMismasDeclaraciones) {
    const auto config = ventpy::RegulatoryConfig::peru();
    EXPECT_EQ(config.standard(), ventpy::RegulatoryStandard::DS024_Peru);
    EXPECT_EQ(ventpy::max_air_velocity_mpm(config.standard()).value(), 250.0);
    EXPECT_FALSE(ventpy::regulation_reference(
        ventpy::RegulatoryTopic::AirVelocityLimits, config).empty());
}
