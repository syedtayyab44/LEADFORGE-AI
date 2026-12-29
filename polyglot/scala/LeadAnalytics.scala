object LeadAnalytics {
  def topIndices(scores: Seq[Int], limit: Int): Seq[Int] = {
    require(limit >= 0, "limit must be non-negative")
    require(scores.forall(s => s >= 0 && s <= 100), "scores must be 0..100")
    scores.indices.sortBy(i => (-scores(i), i)).take(limit)
  }

  def main(args: Array[String]): Unit = {
    val scores = args.toSeq.map(_.toInt)
    println(topIndices(scores, scores.size).mkString(","))
  }
}
