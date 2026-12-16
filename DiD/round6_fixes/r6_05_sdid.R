# r6_05_sdid.R (round 6): copy of round-4 r4_02_sdid.R with identical settings, run on the FILLED panels in data/sdid/
# r4_02_sdid.R  (round 4)
# Synthetic difference-in-differences (Arkhangelsky, Athey, Hirshberg, Imbens and Wager 2021)
# with the authors' R package synthdid 0.0.9 (project-local library ./rlib).
#
# For every balanced panel built by r4_01_build_panel.py (window x outcome x treated
# representation) and every donor pool (all three control states; Andhra Pradesh,
# Karnataka, Maharashtra alone):
#   * synthetic DiD, synthetic control (SC) and plain DiD estimates (same package);
#   * placebo standard error (vcov method "placebo", 200 replications, seed 20171):
#     control districts are repeatedly given Telangana's treatment and the estimator re-run.
#     Like every unit-level method it treats districts as exchangeable and so does NOT
#     capture Telangana-wide shocks; treat it as a lower bound on the uncertainty;
#   * diagnostics: effective number of donor districts (1 / sum of squared unit weights),
#     the five largest donor weights, the two largest time weights, and the pre-period fit
#     (root-mean-square of the treated-minus-synthetic gap after removing its mean, pp);
#   * the effect curve (one effect per post month) and its averages over the first quarter
#     (Jul-Sep 2017), first year (Jul 2017 - Jun 2018) and all post months.
# Extra checks (baseline window, all donors, treated = districts):
#   * STATE PLACEBOS: each control state's districts take Telangana's place as "treated",
#     with the other two control states as donors (Telangana excluded);
#   * TIME PLACEBO: pre-period data only, fake start December 2016.
# Usage: Rscript r4_02_sdid.R

lib <- normalizePath("../round4_sdid/rlib")  # synthdid 0.0.9, installed in round 4
.libPaths(c(lib, .libPaths()))
suppressPackageStartupMessages(library(synthdid))

DONORS <- list(all3 = c("Andhra Pradesh", "Karnataka", "Maharashtra"), AP = "Andhra Pradesh",
               KA = "Karnataka", MH = "Maharashtra")
REPS <- 200
files <- list.files("data/sdid", pattern = "^panel_.*\\.csv$", full.names = TRUE)

month_of <- function(df) { m <- unique(df[, c("t", "month")]); m$month[order(m$t)] }

fit_one <- function(df) {
  setup <- panel.matrices(df, unit = "unit", time = "t", outcome = "y", treatment = "treat")
  Y <- setup$Y; N0 <- setup$N0; T0 <- setup$T0
  sdid <- synthdid_estimate(Y, N0, T0)
  sc <- sc_estimate(Y, N0, T0)
  did <- did_estimate(Y, N0, T0)
  set.seed(20171)
  se <- if (N0 > nrow(Y) - N0) sqrt(vcov(sdid, method = "placebo", replications = REPS)) else NA
  w <- attr(sdid, "weights")
  omega <- as.numeric(w$omega); names(omega) <- rownames(Y)[1:N0]
  lambda <- as.numeric(w$lambda)
  treated_avg <- colMeans(Y[(N0 + 1):nrow(Y), , drop = FALSE])
  synth <- as.numeric(omega %*% Y[1:N0, , drop = FALSE])
  gap_pre <- (treated_avg - synth)[1:T0]
  curve <- as.numeric(synthdid_effect_curve(sdid))
  list(Y = Y, N0 = N0, T0 = T0, sdid = as.numeric(sdid), sc = as.numeric(sc), did = as.numeric(did), se = se,
       omega = sort(omega, decreasing = TRUE), lambda = lambda, curve = curve,
       pre_rmse = sqrt(mean((gap_pre - mean(gap_pre))^2)),
       eff_donors = 1 / sum(omega^2), treated_avg = treated_avg, synth = synth)
}

rows <- list(); curves <- list(); weights <- list(); paths <- list()
for (f in files) {
  base <- sub("^panel_", "", sub("\\.csv$", "", basename(f)))
  parts <- strsplit(base, "_")[[1]]
  window <- parts[1]; rep <- parts[length(parts)]; outcome <- paste(parts[2:(length(parts) - 1)], collapse = "_")
  full <- read.csv(f, stringsAsFactors = FALSE)
  months <- month_of(full)
  for (dn in names(DONORS)) {
    df <- full[full$treated == 1 | full$state %in% DONORS[[dn]], ]
    r <- fit_one(df)
    post_months <- months[(r$T0 + 1):length(months)]
    fq <- mean(r$curve[post_months %in% c("2017-07", "2017-08", "2017-09")])
    fy <- mean(r$curve[post_months >= "2017-07" & post_months <= "2018-06"])
    rows[[length(rows) + 1]] <- data.frame(
      window = window, outcome = outcome, treated_as = rep, donors = dn,
      n_treated = nrow(r$Y) - r$N0, n_donors = r$N0, pre_months = r$T0, post_months = length(post_months),
      sdid = r$sdid, se_placebo = r$se, t_placebo = r$sdid / r$se,
      sc = r$sc, did = r$did, sdid_first_quarter = fq, sdid_first_year = fy,
      sdid_curve_mean = mean(r$curve), pre_fit_rmse = r$pre_rmse, effective_donors = r$eff_donors,
      top_donors = paste(sprintf("%s %.2f", names(r$omega)[1:5], r$omega[1:5]), collapse = "; "),
      top_time_weights = paste(sprintf("%s %.2f", months[1:r$T0][order(-r$lambda)][1:2], sort(r$lambda, decreasing = TRUE)[1:2]),
                               collapse = "; "))
    curves[[length(curves) + 1]] <- data.frame(window = window, outcome = outcome, treated_as = rep, donors = dn,
                                               month = post_months, effect = r$curve)
    weights[[length(weights) + 1]] <- data.frame(window = window, outcome = outcome, treated_as = rep, donors = dn,
                                                 unit = names(r$omega), omega = r$omega)
    paths[[length(paths) + 1]] <- data.frame(window = window, outcome = outcome, treated_as = rep, donors = dn,
                                             month = months, treated = r$treated_avg, synthetic = r$synth,
                                             pre = seq_along(months) <= r$T0)
    cat(sprintf("%-8s %-30s %-9s %-4s SDID %6.2f (placebo SE %5.2f) | SC %6.2f | DiD %6.2f | pre-fit RMSE %.2f | eff. donors %.1f\n",
                window, outcome, rep, dn, r$sdid, r$se, r$sc, r$did, r$pre_rmse, r$eff_donors))
  }
}
res <- do.call(rbind, rows)
write.csv(res, "results/r6_sdid_results.csv", row.names = FALSE)
write.csv(do.call(rbind, curves), "results/r6_sdid_effect_curves.csv", row.names = FALSE)
write.csv(do.call(rbind, weights), "results/r6_sdid_unit_weights.csv", row.names = FALSE)
write.csv(do.call(rbind, paths), "results/r6_sdid_paths.csv", row.names = FALSE)

# ---- extra checks: state placebos and a time placebo (baseline window, districts, all donors)
extra <- list()
for (o in c("public_share", "private_share", "public_share_of_institutional", "public_cs_rate")) {
  full <- read.csv(sprintf("data/sdid/panel_apr2016_%s_districts.csv", o), stringsAsFactors = FALSE)
  for (ps in c("Andhra Pradesh", "Karnataka", "Maharashtra")) {
    df <- full[full$state != "Telangana", ]
    df$treat <- as.integer(df$state == ps & df$post == 1)
    r <- fit_one(df)
    extra[[length(extra) + 1]] <- data.frame(check = "state placebo", outcome = o, pseudo_treated = ps,
                                             estimate = r$sdid, se_placebo = r$se, pre_fit_rmse = r$pre_rmse)
    cat(sprintf("state placebo %-30s %-15s SDID %6.2f (SE %5.2f) pre-fit RMSE %.2f\n", o, ps, r$sdid, r$se, r$pre_rmse))
  }
  pre <- full[full$month < "2017-06", ]
  pre$treat <- as.integer(pre$treated == 1 & pre$month >= "2016-12")
  r <- fit_one(pre)
  extra[[length(extra) + 1]] <- data.frame(check = "time placebo (fake start Dec 2016, pre-period data only)",
                                           outcome = o, pseudo_treated = "Telangana", estimate = r$sdid,
                                           se_placebo = r$se, pre_fit_rmse = r$pre_rmse)
  cat(sprintf("time placebo  %-30s Dec 2016        SDID %6.2f (SE %5.2f)\n", o, r$sdid, r$se))
}
write.csv(do.call(rbind, extra), "results/r6_sdid_placebo_checks.csv", row.names = FALSE)
