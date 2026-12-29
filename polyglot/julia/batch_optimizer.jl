# Select a bounded review batch by evidence and opportunity scores.
# Usage: julia batch_optimizer.jl 12 82 55 91 43
function select_batch(scores::Vector{Int}, limit::Int)
    limit >= 0 || throw(ArgumentError("limit must be non-negative"))
    all(s -> 0 <= s <= 100, scores) || throw(ArgumentError("scores must be 0..100"))
    order = sortperm(eachindex(scores); by=i -> (-scores[i], i))
    return order[1:min(limit, length(order))]
end

if abspath(PROGRAM_FILE) == @__FILE__
    length(ARGS) >= 1 || error("usage: julia batch_optimizer.jl LIMIT SCORE...")
    limit = parse(Int, ARGS[1])
    scores = parse.(Int, ARGS[2:end])
    println(join(select_batch(scores, limit), ","))
end
