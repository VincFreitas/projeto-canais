// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Catálogo de cenários do motor de bonecos. Cada módulo exporta criar(ctx) -> {grupo, luz, ambiente, palco, atualizar}.
// A lista precisa ser igual a bonecos.CENARIOS no Python (o teste confere).
import * as sala from "./sala.js";

export const CENARIOS = { sala };
