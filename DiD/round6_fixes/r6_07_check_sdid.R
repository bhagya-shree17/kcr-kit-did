# r6_07_check_sdid.R (called by r6_07_check.py from the round6_fixes folder)
# Recomputes every round-6 synthetic DiD estimate by hand from the package weights.
lib <- normalizePath("../round4_sdid/rlib"); .libPaths(c(lib, .libPaths()))
suppressPackageStartupMessages(library(synthdid))
D <- list(all3 = c("Andhra Pradesh", "Karnataka", "Maharashtra"), AP = "Andhra Pradesh", KA = "Karnataka", MH = "Maharashtra")
sv <- read.csv("results/r6_sdid_results.csv", stringsAsFactors = FALSE); worst <- 0; n <- 0
for (f in list.files("data/sdid", pattern = "^panel_.*\\.csv$", full.names = TRUE)) {
  b <- sub("^panel_", "", sub("\\.csv$", "", basename(f))); pr <- strsplit(b, "_")[[1]]
  rep <- pr[length(pr)]; o <- paste(pr[2:(length(pr) - 1)], collapse = "_"); full <- read.csv(f, stringsAsFactors = FALSE)
  for (dn in names(D)) {
    df <- full[full$treated == 1 | full$state %in% D[[dn]], ]
    s <- panel.matrices(df, unit = "unit", time = "t", outcome = "y", treatment = "treat"); Y <- s$Y; N0 <- s$N0; T0 <- s$T0
    e <- synthdid_estimate(Y, N0, T0); w <- attr(e, "weights"); tr <- colMeans(Y[(N0 + 1):nrow(Y), , drop = FALSE])
    co <- as.numeric(w$omega %*% Y[1:N0, , drop = FALSE]); po <- (T0 + 1):ncol(Y)
    man <- (mean(tr[po]) - sum(w$lambda * tr[1:T0])) - (mean(co[po]) - sum(w$lambda * co[1:T0]))
    x <- sv$sdid[sv$outcome == o & sv$treated_as == rep & sv$donors == dn]
    worst <- max(worst, abs(man - x), abs(as.numeric(e) - x)); n <- n + 1
  }
}
cat("RESULT", n, worst, "\n")
