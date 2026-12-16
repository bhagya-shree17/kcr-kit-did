# r6_03_honestdid.R  (round 6): copy of the round-3 script with identical settings; reads round-6 data/es_*.json
# HonestDiD sensitivity analysis (Rambachan and Roth 2023) using the authors' R package
# (HonestDiD 0.2.8, installed in the project-local library ./rlib).
#
# Input : data/es_<spec>.json from r3_01_export_es.py (event-study coefficients, pre bins
#         then post bins, reference Apr-May 2017 omitted, with Newey-West covariance).
# Targets (l_vec): average of all post bins; first-year average (Jul 2017 - Jun 2018,
#         bins 1-4); first post bin (Jul-Sep 2017).
# Restrictions:
#   Relative magnitudes (DeltaRM, C-LF confidence set): post-period violations of parallel
#     trends may change by up to Mbar times the largest change between consecutive
#     pre-period bins.
#   Smoothness (DeltaSD, FLCI): the violation's slope may change by at most M (pp) per
#     quarter; M = 0 allows only a linear continuation of the pre-trend.
# Breakdown value: the smallest restriction size on the grid (0 to 2, step 0.1) at which
#   the robust 95% confidence interval includes 0. "none on grid" = excludes 0 throughout.
# Numerical settings (fixed after a first run): the C-LF interval is searched on a grid of
#   1000 points from -40 to +40 pp (the default grid was too narrow: "CI is open at one of
#   the endpoints"); sigma is symmetrised (asymmetry ~1e-15). Every warning is recorded
#   on the row it belongs to (column `warnings`).
# The confidence sets inherit the Newey-West covariance, which is likely too small with one
# treated and one control state (see round 2).
# Usage: Rscript r3_02_honestdid.R [spec_id ...]   (no argument = all specs)

lib <- normalizePath("../round3_sensitivity/rlib")  # HonestDiD 0.2.8, installed in round 3
.libPaths(c(lib, .libPaths()))
suppressPackageStartupMessages({
  library(HonestDiD)
  library(jsonlite)
})

args <- commandArgs(trailingOnly = TRUE)
files <- list.files("data", pattern = "^es_.*\\.json$", full.names = TRUE)
if (length(args)) files <- file.path("data", paste0("es_", args, ".json"))

m_values <- sort(unique(round(c(seq(0, 2, by = 0.1), 0.25, 0.75), 2)))
report_grid <- c(0, 0.25, 0.5, 0.75, 1, 1.5, 2)
GRID_LB <- -40; GRID_UB <- 40; GRID_POINTS <- 1000

capture <- function(expr) {
  w <- character(0)
  val <- withCallingHandlers(expr, warning = function(x) {
    w <<- c(w, conditionMessage(x)); invokeRestart("muffleWarning")
  })
  list(value = val, warnings = paste(unique(gsub("\\s+", " ", w)), collapse = " | "))
}

targets <- function(npost) {
  list(avg_all_post  = rep(1 / npost, npost),
       first_year    = c(rep(1 / 4, 4), rep(0, npost - 4)),
       first_quarter = c(1, rep(0, npost - 1)))
}

breakdown <- function(tab) {
  hit <- tab$M[tab$lb <= 0 & tab$ub >= 0]
  if (length(hit)) min(hit) else NA_real_
}

all_rows <- list(); bd_rows <- list()
for (f in files) {
  s <- fromJSON(f)
  b <- as.numeric(s$betahat); S <- as.matrix(s$sigma); S <- (S + t(S)) / 2
  npre <- s$numPrePeriods; npost <- s$numPostPeriods
  for (tn in names(targets(npost))) {
    l <- targets(npost)[[tn]]
    est <- sum(l * b[(npre + 1):(npre + npost)])
    o <- capture(constructOriginalCS(betahat = b, sigma = S, numPrePeriods = npre, numPostPeriods = npost, l_vec = l))
    all_rows[[length(all_rows) + 1]] <- data.frame(spec = s$spec, target = tn, estimate = est,
      Delta = "none (parallel trends)", M = NA, lb = o$value$lb, ub = o$value$ub, method = "Original", warnings = o$warnings)
    rm_tab <- do.call(rbind, lapply(m_values, function(m) {
      r <- capture(createSensitivityResults_relativeMagnitudes(betahat = b, sigma = S, numPrePeriods = npre,
             numPostPeriods = npost, l_vec = l, Mbarvec = m, grid.lb = GRID_LB, grid.ub = GRID_UB,
             gridPoints = GRID_POINTS))
      data.frame(spec = s$spec, target = tn, estimate = est, Delta = "relative magnitudes", M = m,
                 lb = r$value$lb, ub = r$value$ub, method = r$value$method, warnings = r$warnings)
    }))
    sd_tab <- do.call(rbind, lapply(m_values, function(m) {
      r <- capture(createSensitivityResults(betahat = b, sigma = S, numPrePeriods = npre, numPostPeriods = npost,
                                            l_vec = l, Mvec = m))
      data.frame(spec = s$spec, target = tn, estimate = est, Delta = "smoothness", M = m,
                 lb = r$value$lb, ub = r$value$ub, method = r$value$method, warnings = r$warnings)
    }))
    all_rows[[length(all_rows) + 1]] <- rm_tab
    all_rows[[length(all_rows) + 1]] <- sd_tab
    open_rm <- any(grepl("open at one of the endpoints", rm_tab$warnings))
    bd_rows[[length(bd_rows) + 1]] <- data.frame(
      spec = s$spec, target = tn, estimate = est, original_lb = o$value$lb, original_ub = o$value$ub,
      breakdown_Mbar_relative_magnitudes = breakdown(rm_tab), breakdown_M_smoothness = breakdown(sd_tab),
      rm_rows_with_open_endpoint_warning = sum(grepl("open at one of the endpoints", rm_tab$warnings)),
      sd_rows_with_solver_warning = sum(grepl("inaccurate", sd_tab$warnings)))
    cat(sprintf("%-46s %-13s est %6.2f | orig [%6.2f, %6.2f] | breakdown RM %s | SD %s | open-endpoint rows %d\n",
                s$spec, tn, est, o$value$lb, o$value$ub,
                ifelse(is.na(breakdown(rm_tab)), "none<=2", format(breakdown(rm_tab))),
                ifelse(is.na(breakdown(sd_tab)), "none<=2", format(breakdown(sd_tab))),
                sum(grepl("open at one of the endpoints", rm_tab$warnings))))
  }
}
res <- do.call(rbind, all_rows); bd <- do.call(rbind, bd_rows)
tag <- if (length(args)) paste0("_", paste(args, collapse = "_")) else ""
write.csv(res, file.path("results", paste0("honestdid_results", tag, ".csv")), row.names = FALSE)
write.csv(bd, file.path("results", paste0("honestdid_breakdown", tag, ".csv")), row.names = FALSE)
