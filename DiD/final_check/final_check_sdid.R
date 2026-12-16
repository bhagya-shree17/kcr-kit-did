# final_check_sdid.R  (called by final_check.py, working directory DiD/round4_sdid)
# Recomputes every saved synthetic DiD estimate by hand from the package's unit and time
# weights: tau = (treated post mean - lambda-weighted treated pre mean)
#              - (omega-weighted donor post mean - lambda-weighted omega-weighted donor pre mean)
# and checks it against results/sdid_results.csv and the effect-curve mean.
lib <- normalizePath("rlib"); .libPaths(c(lib, .libPaths()))
suppressPackageStartupMessages(library(synthdid))
DONORS <- list(all3 = c("Andhra Pradesh", "Karnataka", "Maharashtra"), AP = "Andhra Pradesh",
               KA = "Karnataka", MH = "Maharashtra")
saved <- read.csv("results/sdid_results.csv", stringsAsFactors = FALSE)
worst <- 0; worst_curve <- 0; n <- 0
for (f in list.files("data", pattern = "^panel_.*\\.csv$", full.names = TRUE)) {
  base <- sub("^panel_", "", sub("\\.csv$", "", basename(f))); parts <- strsplit(base, "_")[[1]]
  window <- parts[1]; rep <- parts[length(parts)]; outcome <- paste(parts[2:(length(parts) - 1)], collapse = "_")
  full <- read.csv(f, stringsAsFactors = FALSE)
  for (dn in names(DONORS)) {
    df <- full[full$treated == 1 | full$state %in% DONORS[[dn]], ]
    s <- panel.matrices(df, unit = "unit", time = "t", outcome = "y", treatment = "treat")
    Y <- s$Y; N0 <- s$N0; T0 <- s$T0
    e <- synthdid_estimate(Y, N0, T0); w <- attr(e, "weights")
    tr <- colMeans(Y[(N0 + 1):nrow(Y), , drop = FALSE]); co <- as.numeric(w$omega %*% Y[1:N0, , drop = FALSE])
    post <- (T0 + 1):ncol(Y)
    manual <- (mean(tr[post]) - sum(w$lambda * tr[1:T0])) - (mean(co[post]) - sum(w$lambda * co[1:T0]))
    sv <- saved$sdid[saved$window == window & saved$outcome == outcome & saved$treated_as == rep & saved$donors == dn]
    worst <- max(worst, abs(manual - sv), abs(as.numeric(e) - sv))
    worst_curve <- max(worst_curve, abs(mean(synthdid_effect_curve(e)) - sv))
    n <- n + 1
  }
}
cat("RESULT", n, worst, worst_curve, "\n")
